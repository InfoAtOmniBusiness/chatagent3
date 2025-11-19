# Quick Start Guide

Get your voice agent running in 5 minutes.

## Prerequisites

- Docker and Docker Compose installed
- 32 GB RAM minimum
- 8+ CPU cores

## Steps

### 1. Clone and Configure

```bash
git clone <repository-url> voice-agent-stack
cd voice-agent-stack
cp .env.example .env
```

### 2. Launch

```bash
docker compose up -d
```

**Note**: First launch will take 10-30 minutes to download models.

### 3. Monitor Progress

```bash
docker compose logs -f
```

Wait for these messages:
- `ollama` → "successfully pulled llama3.1:8b"
- `orchestrator` → "Server ready at 0.0.0.0:8000"

### 4. Access

Open your browser to:
- **Local**: http://localhost:8080
- **Network**: http://YOUR_SERVER_IP:8080

### 5. Use

1. Click the microphone button
2. Speak your question
3. Release the button
4. Listen to the response

## What's Running?

- **Port 8080**: Frontend web UI
- **Port 8000**: Orchestrator API
- **Port 11434**: Ollama LLM
- **Port 8001**: Whisper STT
- **Port 8002**: Kokoro TTS

## Common Commands

```bash
# View all services
docker compose ps

# View logs
docker compose logs -f

# Restart a service
docker compose restart orchestrator

# Stop everything
docker compose down

# Stop and remove all data
docker compose down -v
```

## Troubleshooting

### "Service unhealthy"
Wait a few more minutes. Model downloads can be slow.

### "Out of memory"
You need at least 32 GB RAM. Try using a smaller model:
```bash
# Edit .env
LLM_MODEL_NAME=llama3.1:3b
docker compose restart ollama orchestrator
```

### "Can't hear audio"
- Check browser permissions for microphone
- Try Chrome or Edge browser
- Check browser console for errors

## Next Steps

- Read [README.md](README.md) for detailed configuration
- Read [DEPLOYMENT.md](DEPLOYMENT.md) for production setup with HTTPS
- Customize the system prompt in `.env`
- Enable transcript logging with `LOG_TRANSCRIPTS=true`

## Need Help?

Check the logs first:
```bash
docker compose logs orchestrator
```

Most issues are related to:
1. Insufficient memory
2. Model download timeouts
3. Browser permissions
