"""Main FastAPI server for voice agent orchestrator."""
import asyncio
import base64
import json
import logging
import uuid
from datetime import datetime
from typing import Dict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from config import config
from llm_client import OllamaClient
from stt_client import WhisperClient
from tts_client import KokoroClient
from conversation_manager import ConversationManager
from utils.audio import pcm_to_wav, split_into_sentences

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="Voice Agent Orchestrator", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global clients
ollama_client: OllamaClient | None = None
whisper_client: WhisperClient | None = None
kokoro_client: KokoroClient | None = None

# Active sessions
sessions: Dict[str, ConversationManager] = {}


@app.on_event("startup")
async def startup_event():
    """Initialize clients on startup."""
    global ollama_client, whisper_client, kokoro_client
    
    logger.info("Starting Voice Agent Orchestrator...")
    config.validate()
    
    # Initialize clients
    ollama_client = OllamaClient()
    whisper_client = WhisperClient()
    kokoro_client = KokoroClient()
    
    await ollama_client.initialize()
    await whisper_client.initialize()
    await kokoro_client.initialize()
    
    # Health checks
    logger.info("Performing health checks...")
    ollama_ok = await ollama_client.health_check()
    whisper_ok = await whisper_client.health_check()
    kokoro_ok = await kokoro_client.health_check()
    
    logger.info(f"Ollama: {'✓' if ollama_ok else '✗'}")
    logger.info(f"Whisper: {'✓' if whisper_ok else '✗'}")
    logger.info(f"Kokoro: {'✓' if kokoro_ok else '✗'}")
    
    if not all([ollama_ok, whisper_ok, kokoro_ok]):
        logger.warning("Some services are not ready. Proceeding anyway...")
    
    logger.info(f"Server ready at {config.HOST}:{config.PORT}")


@app.on_event("shutdown")
async def shutdown_event():
    """Clean up clients on shutdown."""
    logger.info("Shutting down Voice Agent Orchestrator...")
    
    if ollama_client:
        await ollama_client.close()
    if whisper_client:
        await whisper_client.close()
    if kokoro_client:
        await kokoro_client.close()


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "Voice Agent Orchestrator",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "active_sessions": len(sessions)
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    Main WebSocket endpoint for voice agent interaction.
    
    Protocol:
    - Client sends: {"type": "audio", "data": "<base64-encoded-pcm>"}
    - Client sends: {"type": "end_turn"}
    - Server sends: {"type": "transcript_partial", "text": "..."}
    - Server sends: {"type": "transcript_final", "text": "..."}
    - Server sends: {"type": "assistant_text", "text": "...", "final": false}
    - Server sends: {"type": "audio", "data": "<base64-encoded-wav>"}
    """
    await websocket.accept()
    
    # Create session
    session_id = str(uuid.uuid4())
    conversation = ConversationManager(session_id)
    sessions[session_id] = conversation
    
    logger.info(f"WebSocket connected: {session_id}")
    
    # Send session info
    await websocket.send_json({
        "type": "session_started",
        "session_id": session_id
    })
    
    # Audio buffer for current turn
    audio_buffer = bytearray()
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_json()
            msg_type = data.get("type")
            
            if msg_type == "audio":
                # Accumulate audio data
                audio_b64 = data.get("data", "")
                if audio_b64:
                    audio_chunk = base64.b64decode(audio_b64)
                    audio_buffer.extend(audio_chunk)
            
            elif msg_type == "end_turn":
                # User finished speaking - process the turn
                if audio_buffer:
                    await process_user_turn(
                        websocket,
                        conversation,
                        bytes(audio_buffer)
                    )
                    audio_buffer.clear()
                else:
                    logger.warning(f"[{session_id}] Empty audio buffer on end_turn")
            
            elif msg_type == "ping":
                # Keep-alive ping
                await websocket.send_json({"type": "pong"})
            
            else:
                logger.warning(f"[{session_id}] Unknown message type: {msg_type}")
    
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error [{session_id}]: {e}", exc_info=True)
    finally:
        # Clean up session
        if session_id in sessions:
            del sessions[session_id]
        logger.info(f"Session cleaned up: {session_id}")


async def process_user_turn(websocket: WebSocket, conversation: ConversationManager, audio_data: bytes):
    """
    Process a complete user turn: STT -> LLM -> TTS.
    
    Args:
        websocket: WebSocket connection
        conversation: Conversation manager
        audio_data: Raw PCM audio data from user
    """
    session_id = conversation.session_id
    
    try:
        # Step 1: Speech-to-Text
        logger.info(f"[{session_id}] Processing {len(audio_data)} bytes of audio")
        
        # Convert PCM to WAV for Whisper
        wav_data = pcm_to_wav(audio_data, sample_rate=config.AUDIO_SAMPLE_RATE)
        
        # Transcribe
        transcript = await whisper_client.transcribe(wav_data)
        
        if not transcript:
            logger.warning(f"[{session_id}] No transcript received")
            await websocket.send_json({
                "type": "error",
                "message": "Could not transcribe audio"
            })
            return
        
        # Send final transcript to client
        await websocket.send_json({
            "type": "transcript_final",
            "text": transcript
        })
        
        # Add to conversation
        conversation.add_user_message(transcript)
        
        # Step 2: Generate LLM response
        logger.info(f"[{session_id}] Generating LLM response")
        
        assistant_text = ""
        text_buffer = ""
        
        async for chunk in ollama_client.stream_reply(conversation.get_messages()):
            assistant_text += chunk
            text_buffer += chunk
            
            # Send incremental text to client
            await websocket.send_json({
                "type": "assistant_text",
                "text": chunk,
                "final": False
            })
            
            # Check if we have a complete sentence to synthesize
            if any(punct in text_buffer for punct in ['. ', '! ', '? ', '\n']):
                sentences = split_into_sentences(text_buffer)
                
                # Synthesize all complete sentences
                for sentence in sentences[:-1]:  # All but the last (incomplete) one
                    await synthesize_and_send(websocket, sentence)
                
                # Keep the last incomplete part in buffer
                text_buffer = sentences[-1] if sentences else ""
        
        # Synthesize any remaining text
        if text_buffer.strip():
            await synthesize_and_send(websocket, text_buffer)
        
        # Send final assistant text
        await websocket.send_json({
            "type": "assistant_text",
            "text": "",
            "final": True
        })
        
        # Add to conversation
        conversation.add_assistant_message(assistant_text)
        
        logger.info(f"[{session_id}] Turn completed")
    
    except Exception as e:
        logger.error(f"[{session_id}] Error processing turn: {e}", exc_info=True)
        await websocket.send_json({
            "type": "error",
            "message": str(e)
        })


async def synthesize_and_send(websocket: WebSocket, text: str):
    """
    Synthesize text to speech and send to client.
    
    Args:
        websocket: WebSocket connection
        text: Text to synthesize
    """
    if not text.strip():
        return
    
    try:
        # Synthesize speech
        audio_data = await kokoro_client.synthesize(text)
        
        if audio_data:
            # Encode as base64 and send
            audio_b64 = base64.b64encode(audio_data).decode('utf-8')
            await websocket.send_json({
                "type": "audio",
                "data": audio_b64
            })
            
            logger.debug(f"Sent {len(audio_data)} bytes of audio")
    
    except Exception as e:
        logger.error(f"Error synthesizing text: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=config.HOST,
        port=config.PORT,
        log_level="info"
    )
