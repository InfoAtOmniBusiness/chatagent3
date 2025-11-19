# Architecture Documentation

This document provides detailed technical information about the Voice Agent Stack architecture, data flow, and implementation details.

## System Overview

The Voice Agent Stack is a microservices-based application that enables real-time voice conversations with a locally-hosted LLM. The system is designed for CPU-only environments and optimized for low-latency interactions.

## Component Architecture

### 1. Frontend (Browser-based UI)

**Technology**: Vanilla JavaScript, HTML5, CSS3

**Responsibilities**:
- Capture microphone audio using Web Audio API
- Convert audio to 16kHz mono PCM format
- Stream audio to backend via WebSocket
- Display real-time transcripts and assistant responses
- Play synthesized audio responses

**Key Files**:
- `frontend/public/index.html` - Main HTML structure
- `frontend/public/app.js` - WebSocket client and audio handling
- `frontend/public/styles.css` - UI styling

**Audio Processing**:
- Uses `ScriptProcessorNode` to capture audio at 16kHz
- Converts Float32 PCM to Int16 PCM
- Base64 encodes audio chunks for WebSocket transmission
- Decodes and plays WAV audio from server

### 2. Orchestrator (Python/FastAPI)

**Technology**: Python 3.11, FastAPI, aiohttp, WebSockets

**Responsibilities**:
- Manage WebSocket connections
- Route audio to STT service
- Maintain conversation state
- Stream LLM responses
- Coordinate TTS synthesis
- Handle session management

**Key Files**:
- `orchestrator/server.py` - Main FastAPI application
- `orchestrator/llm_client.py` - Ollama integration
- `orchestrator/stt_client.py` - Whisper integration
- `orchestrator/tts_client.py` - Kokoro integration
- `orchestrator/conversation_manager.py` - State management
- `orchestrator/config.py` - Configuration management

**Data Flow**:
```
WebSocket → Audio Buffer → STT → Transcript → LLM → Text Chunks → TTS → Audio → WebSocket
```

**Session Management**:
- Each WebSocket connection creates a unique session
- Conversation history maintained per session
- Automatic context window trimming
- Optional transcript logging to disk

### 3. LLM Service (Ollama)

**Technology**: Ollama (official Docker image)

**Responsibilities**:
- Run local LLM inference
- Provide streaming chat API
- Manage model loading and caching

**Default Model**: `llama3.1:8b`
- Quantized for CPU efficiency
- ~6-8 GB RAM usage
- Good balance of quality and speed

**API Integration**:
- Uses Ollama's `/api/chat` endpoint
- Streaming NDJSON responses
- Configurable temperature and context window

**Performance Considerations**:
- Thread count configurable via `LLM_NUM_THREAD`
- Context window set to 4096 tokens by default
- Automatic model download on first run

### 4. STT Service (whisper.cpp)

**Technology**: whisper.cpp (C++ implementation of OpenAI Whisper)

**Responsibilities**:
- Transcribe audio to text
- Provide HTTP inference endpoint
- Manage Whisper model loading

**Default Model**: `small.en`
- ~500 MB model size
- Good accuracy for English
- Fast inference on CPU

**API**:
- HTTP POST to `/inference` with WAV file
- Returns JSON with transcribed text
- Supports multiple model sizes

**Performance**:
- Optimized with AVX/AVX2 instructions
- Multi-threaded inference
- Configurable thread count

### 5. TTS Service (Kokoro)

**Technology**: Python, FastAPI, Kokoro TTS (or fallback implementation)

**Responsibilities**:
- Synthesize text to speech
- Provide HTTP synthesis endpoint
- Manage TTS model loading

**API**:
- HTTP POST to `/synthesize` with JSON payload
- Returns WAV audio data
- Configurable voice selection

**Implementation Notes**:
- Includes fallback TTS if Kokoro is unavailable
- Optimized for CPU inference
- Supports streaming synthesis

### 6. Reverse Proxy (Caddy/Nginx)

**Technology**: Caddy 2 or Nginx

**Responsibilities**:
- HTTPS/TLS termination
- WebSocket proxying
- Static file serving
- Request routing

**Features**:
- Automatic SSL with Let's Encrypt (Caddy)
- WebSocket upgrade handling
- Compression (gzip)
- Security headers

## Data Flow

### Complete Interaction Flow

```
1. User clicks "Talk" button
   ↓
2. Browser captures microphone audio
   ↓
3. Audio converted to 16kHz mono PCM
   ↓
4. PCM chunks sent via WebSocket (base64 encoded)
   ↓
5. Orchestrator accumulates audio buffer
   ↓
6. User releases button → "end_turn" message
   ↓
7. Orchestrator converts PCM to WAV
   ↓
8. WAV sent to Whisper STT service
   ↓
9. Whisper returns transcript
   ↓
10. Transcript sent to browser (display)
    ↓
11. Transcript added to conversation history
    ↓
12. Conversation sent to Ollama LLM
    ↓
13. LLM streams response tokens
    ↓
14. Tokens buffered into sentences
    ↓
15. Each sentence sent to Kokoro TTS
    ↓
16. TTS returns WAV audio
    ↓
17. Audio sent to browser (base64 encoded)
    ↓
18. Browser decodes and plays audio
    ↓
19. Assistant text displayed in UI
    ↓
20. Ready for next turn
```

## WebSocket Protocol

### Client → Server Messages

```json
{
  "type": "audio",
  "data": "<base64-encoded-pcm>"
}
```

```json
{
  "type": "end_turn"
}
```

```json
{
  "type": "ping"
}
```

### Server → Client Messages

```json
{
  "type": "session_started",
  "session_id": "uuid"
}
```

```json
{
  "type": "transcript_partial",
  "text": "partial transcript..."
}
```

```json
{
  "type": "transcript_final",
  "text": "final transcript"
}
```

```json
{
  "type": "assistant_text",
  "text": "response chunk",
  "final": false
}
```

```json
{
  "type": "audio",
  "data": "<base64-encoded-wav>"
}
```

```json
{
  "type": "error",
  "message": "error description"
}
```

## State Management

### Conversation State

Each session maintains:
- **Session ID**: Unique identifier
- **Message History**: List of user/assistant turns
- **System Prompt**: Initial instruction for LLM
- **Creation Time**: Session start timestamp

### Context Window Management

To prevent exceeding the LLM's context window:
1. Estimate token count (rough: 4 chars per token)
2. Keep system prompt (always first message)
3. Keep most recent messages that fit in 80% of context
4. Discard oldest messages when limit reached

### Transcript Logging

When enabled (`LOG_TRANSCRIPTS=true`):
- Each message logged to JSONL file
- One file per session: `{session_id}.jsonl`
- Stored in `data/logs/` directory
- Format:
  ```json
  {
    "timestamp": "2025-01-01T12:00:00",
    "session_id": "uuid",
    "role": "user|assistant",
    "content": "message text"
  }
  ```

## Performance Optimization

### CPU Optimization

1. **Thread Allocation**:
   - Whisper: 4 threads (configurable)
   - Ollama: 8 threads (configurable)
   - Avoid over-subscription

2. **Model Selection**:
   - Smaller models = faster inference
   - Trade-off: speed vs. quality
   - Recommended: `llama3.1:8b` + `small.en`

3. **Compiler Optimizations**:
   - whisper.cpp built with AVX/AVX2/FMA
   - Ollama uses optimized GGML backend

### Memory Optimization

1. **Model Quantization**:
   - Ollama models are quantized (4-bit or 8-bit)
   - Reduces memory footprint
   - Minimal quality loss

2. **Context Window**:
   - Limit to 4096 tokens
   - Automatic trimming of old messages
   - Prevents memory growth

3. **Audio Buffering**:
   - Stream audio in small chunks
   - Clear buffers after processing
   - Avoid accumulating large buffers

### Latency Optimization

1. **Streaming**:
   - LLM responses streamed token-by-token
   - TTS synthesizes sentence-by-sentence
   - Audio played as soon as available

2. **Sentence Splitting**:
   - Split LLM output on punctuation
   - Start TTS before full response complete
   - Reduces perceived latency

3. **Concurrent Processing**:
   - Async I/O throughout stack
   - Non-blocking WebSocket handling
   - Parallel TTS synthesis (future enhancement)

## Security Considerations

### Network Security

- All services communicate on internal Docker network
- Only reverse proxy exposed to public internet
- HTTPS enforced in production
- WebSocket connections encrypted (WSS)

### Data Privacy

- Audio data not persisted by default
- Transcript logging optional and configurable
- No data sent to external services
- All processing local

### Input Validation

- Audio data size limits
- WebSocket message validation
- Timeout on long-running operations
- Health checks for all services

## Scalability

### Current Limitations

- Single-instance design
- No load balancing
- Session state in-memory
- One concurrent user per session

### Future Enhancements

1. **Horizontal Scaling**:
   - Redis for session state
   - Multiple orchestrator instances
   - Load balancer in front

2. **Resource Pooling**:
   - Shared Ollama instance
   - STT/TTS request queuing
   - Connection pooling

3. **Caching**:
   - Cache common TTS phrases
   - LLM response caching
   - Model preloading

## Monitoring and Debugging

### Health Checks

All services expose health endpoints:
- Orchestrator: `GET /health`
- STT: `GET /health`
- TTS: `GET /health`
- Ollama: `GET /api/tags`

### Logging

Structured logging throughout:
- INFO: Normal operations
- DEBUG: Detailed flow
- WARNING: Recoverable issues
- ERROR: Failures

### Metrics

Monitor via `docker stats`:
- CPU usage per service
- Memory consumption
- Network I/O
- Disk usage

## Extension Points

### Adding New LLM Models

1. Update `LLM_MODEL_NAME` in `.env`
2. Restart Ollama service
3. Model auto-downloaded on startup

### Adding New Voices

1. Configure TTS service with new voice models
2. Update `TTS_VOICE_ID` in `.env`
3. Restart TTS and orchestrator services

### Custom System Prompts

1. Edit `SYSTEM_PROMPT` in `.env`
2. Restart orchestrator
3. New sessions use updated prompt

### Function Calling / Tools

Future enhancement to add:
- Tool definitions in orchestrator
- LLM function calling support
- Tool execution middleware
- Result integration into conversation

## Technology Choices

### Why FastAPI?

- Native async/await support
- WebSocket support
- Automatic API documentation
- Type hints and validation
- High performance

### Why whisper.cpp?

- Fast CPU inference
- Lower memory usage than Python Whisper
- HTTP server mode
- Active development

### Why Ollama?

- Easy model management
- Optimized for CPU
- Streaming API
- Large model library
- Docker support

### Why Docker Compose?

- Simple deployment
- Service isolation
- Easy configuration
- Portable across environments
- Built-in networking

## References

- [Ollama Documentation](https://github.com/ollama/ollama)
- [whisper.cpp](https://github.com/ggerganov/whisper.cpp)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Web Audio API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API)
