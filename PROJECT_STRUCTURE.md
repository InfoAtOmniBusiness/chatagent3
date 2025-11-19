# Project Structure

```
voice-agent-stack/
├── README.md                          # Main documentation
├── QUICKSTART.md                      # Quick start guide
├── DEPLOYMENT.md                      # Production deployment guide
├── ARCHITECTURE.md                    # Technical architecture documentation
├── LICENSE                            # MIT License
├── .gitignore                         # Git ignore rules
├── .env.example                       # Example environment variables
├── docker-compose.yml                 # Docker Compose orchestration
│
├── orchestrator/                      # Python orchestrator service
│   ├── Dockerfile                     # Orchestrator container image
│   ├── requirements.txt               # Python dependencies
│   ├── server.py                      # Main FastAPI application
│   ├── config.py                      # Configuration management
│   ├── llm_client.py                  # Ollama LLM client
│   ├── stt_client.py                  # Whisper STT client
│   ├── tts_client.py                  # Kokoro TTS client
│   ├── conversation_manager.py        # Session state management
│   └── utils/
│       └── audio.py                   # Audio processing utilities
│
├── stt/                               # Speech-to-text service
│   ├── Dockerfile                     # whisper.cpp container image
│   └── download-model.sh              # Whisper model download script
│
├── tts/                               # Text-to-speech service
│   ├── Dockerfile                     # Kokoro TTS container image
│   ├── server.py                      # TTS HTTP server
│   └── download-models.sh             # TTS model download script
│
├── frontend/                          # Web UI
│   ├── Dockerfile                     # Frontend container image
│   ├── nginx.conf                     # Nginx configuration for frontend
│   └── public/
│       ├── index.html                 # Main HTML page
│       ├── app.js                     # WebSocket client & audio handling
│       └── styles.css                 # UI styling
│
├── nginx/                             # Reverse proxy configurations
│   ├── Caddyfile                      # Caddy configuration (with auto-HTTPS)
│   └── nginx.conf                     # Nginx configuration (alternative)
│
└── data/                              # Persistent data (created at runtime)
    ├── ollama/                        # Ollama models storage
    ├── whisper-models/                # Whisper models storage
    ├── tts-models/                    # TTS models storage
    ├── logs/                          # Conversation logs (if enabled)
    ├── caddy-data/                    # Caddy data (SSL certificates)
    └── caddy-config/                  # Caddy configuration cache
```

## File Descriptions

### Root Level

- **README.md**: Comprehensive documentation including architecture overview, setup instructions, and configuration guide
- **QUICKSTART.md**: Minimal steps to get the system running quickly
- **DEPLOYMENT.md**: Detailed production deployment instructions with HTTPS setup
- **ARCHITECTURE.md**: In-depth technical documentation of system design and data flow
- **LICENSE**: MIT License for the project
- **.gitignore**: Specifies files to exclude from version control
- **.env.example**: Template for environment variables configuration
- **docker-compose.yml**: Defines all services and their relationships

### Orchestrator Service

The brain of the system that coordinates all other services.

- **server.py**: FastAPI application with WebSocket endpoints
- **config.py**: Centralized configuration from environment variables
- **llm_client.py**: Async client for Ollama chat API with streaming
- **stt_client.py**: Client for whisper.cpp HTTP API
- **tts_client.py**: Client for Kokoro TTS HTTP API
- **conversation_manager.py**: Manages conversation history and context
- **utils/audio.py**: Audio format conversion and processing utilities

### STT Service

Speech-to-text using whisper.cpp.

- **Dockerfile**: Builds whisper.cpp from source with CPU optimizations
- **download-model.sh**: Downloads the specified Whisper model on first run

### TTS Service

Text-to-speech using Kokoro TTS.

- **Dockerfile**: Sets up Python environment and Kokoro dependencies
- **server.py**: FastAPI server exposing TTS synthesis endpoint
- **download-models.sh**: Downloads TTS models (placeholder for actual URLs)

### Frontend

Browser-based user interface.

- **index.html**: Single-page application structure
- **app.js**: WebSocket client, audio capture, and playback logic
- **styles.css**: Modern, responsive UI styling
- **nginx.conf**: Nginx configuration for serving static files and proxying WebSocket

### Reverse Proxy

HTTPS and routing layer.

- **Caddyfile**: Caddy 2 configuration with automatic Let's Encrypt SSL
- **nginx.conf**: Alternative Nginx configuration for manual SSL setup

### Data Directory

Created automatically at runtime. Contains:

- **ollama/**: Downloaded LLM models (several GB)
- **whisper-models/**: Whisper STT models (~500 MB for small.en)
- **tts-models/**: TTS voice models
- **logs/**: Conversation transcripts (if logging enabled)
- **caddy-data/**: SSL certificates and Caddy state
- **caddy-config/**: Caddy configuration cache

## Key Technologies

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Orchestrator | Python 3.11, FastAPI | Async coordination and WebSocket handling |
| LLM | Ollama | Local language model inference |
| STT | whisper.cpp | Fast CPU-based speech recognition |
| TTS | Kokoro TTS | Neural text-to-speech synthesis |
| Frontend | Vanilla JS, Web Audio API | Browser-based voice interface |
| Reverse Proxy | Caddy 2 / Nginx | HTTPS termination and routing |
| Containerization | Docker, Docker Compose | Service isolation and deployment |

## Service Ports

| Service | Internal Port | External Port | Purpose |
|---------|--------------|---------------|---------|
| Frontend | 80 | 8080 | Web UI |
| Orchestrator | 8000 | 8000 | WebSocket API |
| Ollama | 11434 | 11434 | LLM API |
| STT (Whisper) | 8001 | 8001 | Speech-to-text |
| TTS (Kokoro) | 8002 | 8002 | Text-to-speech |
| Reverse Proxy | 80, 443 | 80, 443 | HTTPS (production) |

## Data Flow

```
Browser (Frontend)
    ↕ WebSocket
Nginx/Caddy (Reverse Proxy)
    ↕ WebSocket
Orchestrator
    ├→ STT (Whisper) ← Audio
    ├→ LLM (Ollama) ← Text
    └→ TTS (Kokoro) ← Text
```

## Configuration Files

All services are configured via environment variables defined in `.env`:

- `LLM_MODEL_NAME`: Which Ollama model to use
- `WHISPER_MODEL_SIZE`: Which Whisper model to use
- `TTS_VOICE_ID`: Which TTS voice to use
- `SYSTEM_PROMPT`: Instructions for the assistant
- `LOG_TRANSCRIPTS`: Enable/disable conversation logging
- `PUBLIC_URL`: Your domain name (for HTTPS)

## Build Process

When you run `docker compose up -d`:

1. **Orchestrator**: Installs Python dependencies, copies source code
2. **STT**: Compiles whisper.cpp from source, downloads model
3. **TTS**: Installs Python dependencies, downloads TTS models
4. **Frontend**: Copies static files to nginx
5. **Ollama**: Uses official image, downloads LLM model
6. **Reverse Proxy**: Uses official Caddy/Nginx image

## Runtime Behavior

On startup:

1. All services start in parallel
2. Ollama pulls the specified model (if not cached)
3. Whisper downloads its model (if not cached)
4. TTS downloads voice models (if not cached)
5. Orchestrator waits for all services to be healthy
6. Frontend becomes accessible via browser
7. User can start voice conversations

## Extending the System

### Adding a New Service

1. Create a new directory with Dockerfile
2. Add service definition to `docker-compose.yml`
3. Create client in orchestrator (if needed)
4. Update documentation

### Modifying the Frontend

1. Edit files in `frontend/public/`
2. Rebuild frontend container: `docker compose up -d --build frontend`
3. Refresh browser (hard refresh to clear cache)

### Changing the LLM Provider

1. Replace Ollama service in `docker-compose.yml`
2. Update `llm_client.py` to use new API
3. Update configuration in `.env`

### Adding Function Calling

1. Define tools in orchestrator
2. Modify LLM client to handle function calls
3. Implement tool execution logic
4. Integrate results back into conversation
