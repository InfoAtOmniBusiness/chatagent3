"""Configuration management for the voice agent orchestrator."""
import os
from typing import Optional


class Config:
    """Centralized configuration from environment variables."""
    
    # LLM (Ollama) settings
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "http://ollama:11434")
    LLM_MODEL_NAME: str = os.getenv("LLM_MODEL_NAME", "llama3.1:8b")
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.7"))
    LLM_NUM_CTX: int = int(os.getenv("LLM_NUM_CTX", "4096"))
    LLM_NUM_THREAD: int = int(os.getenv("LLM_NUM_THREAD", "8"))
    
    # STT (Whisper) settings
    WHISPER_URL: str = os.getenv("WHISPER_URL", "http://stt:8001")
    WHISPER_MODEL_SIZE: str = os.getenv("WHISPER_MODEL_SIZE", "small.en")
    
    # TTS (Kokoro) settings
    TTS_URL: str = os.getenv("TTS_URL", "http://tts:8002")
    TTS_VOICE_ID: str = os.getenv("TTS_VOICE_ID", "en-default-1")
    
    # System prompt
    SYSTEM_PROMPT: str = os.getenv(
        "SYSTEM_PROMPT",
        "You are a helpful, friendly real-time voice assistant. Keep your responses "
        "concise and conversational, as they will be spoken aloud to the user."
    )
    
    # Logging
    LOG_TRANSCRIPTS: bool = os.getenv("LOG_TRANSCRIPTS", "false").lower() == "true"
    LOG_DIR: str = os.getenv("LOG_DIR", "/app/logs")
    
    # Server settings
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    PUBLIC_URL: str = os.getenv("PUBLIC_URL", "http://localhost")
    
    # Voice activity detection
    VAD_SILENCE_THRESHOLD_MS: int = int(os.getenv("VAD_SILENCE_THRESHOLD_MS", "1500"))
    
    # Audio settings
    AUDIO_SAMPLE_RATE: int = 16000
    AUDIO_CHANNELS: int = 1
    
    @classmethod
    def validate(cls) -> None:
        """Validate configuration on startup."""
        required = [
            "LLM_BASE_URL",
            "LLM_MODEL_NAME",
            "WHISPER_URL",
            "TTS_URL",
        ]
        missing = [key for key in required if not getattr(cls, key)]
        if missing:
            raise ValueError(f"Missing required config: {', '.join(missing)}")


config = Config()
