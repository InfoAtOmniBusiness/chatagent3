# Real-Time Voice Agent Stack (for Existing Nginx)

This project provides a self-hosted, production-ready real-time voice agent stack designed to be integrated with an existing Nginx server. It uses Ollama for the LLM, whisper.cpp for speech-to-text, and Kokoro TTS for text-to-speech, all orchestrated by a Python-based server and accessed through a browser-based frontend.

## Architecture

The stack is fully containerized and designed to run behind your existing Nginx reverse proxy:

```
+-----------------------------------+
|        Existing Nginx Server      |
|  (Handles HTTPS on ports 80/443)  |
+-----------------------------------+
       | (Proxy to localhost:8080)
       | (Proxy to localhost:8000 for WS)
       v
+-----------------------------------+
|           Docker Network          |
|-----------------------------------|
| +-------------------------------+ |
| | Frontend (Nginx) @ :8080      | |
| +-------------------------------+ |
| +-------------------------------+ |
| | Orchestrator (Python) @ :8000 | |
| +-------------------------------+ |
|   |       |       |               |
|   v       v       v               |
| +--------+ +-------+ +-------+   |
| | STT    | | LLM   | | TTS   |   |
| | Whisper| | Ollama| | Kokoro|   |
| +--------+ +-------+ +-------+   |
+-----------------------------------+

```

- **Existing Nginx**: Your own Nginx instance handles HTTPS and routes traffic to the Docker services.
- **Frontend**: A simple, single-page web application served by a dedicated Nginx container on `localhost:8080`.
- **Orchestrator**: The core of the application, running on `localhost:8000`. It manages WebSocket connections, routes audio to the STT service, sends transcribed text to the LLM, and streams the LLM's response to the TTS service and back to the client.
- **LLM (Ollama)**: Runs a local large language model on `localhost:11434`.
- **STT (whisper.cpp)**: Provides fast, streaming-capable speech-to-text on `localhost:8001`.
- **TTS (Kokoro)**: Synthesizes text into speech on `localhost:8002`.

## Getting Started

### Prerequisites

- **Docker**: [Install Docker](https://docs.docker.com/engine/install/)
- **Docker Compose**: [Install Docker Compose](https://docs.docker.com/compose/install/)
- **An existing Nginx server** running on your host machine.

### Installation

1.  **Clone the repository:**

    ```bash
    git clone <repository-url>
    cd voice-agent-stack
    ```

2.  **Create an environment file:**

    Copy the example environment file. The defaults are fine for a local setup.

    ```bash
    cp .env.example .env
    ```

3.  **Launch the stack:**

    ```bash
    docker compose up -d
    ```

    The first time you run this, it will build the Docker images and download the necessary models, which may take some time. All services will be exposed only on `127.0.0.1` (localhost).

4.  **Configure your Nginx server:**

    You need to add a new `server` block to your Nginx configuration to proxy requests to the voice agent services. A complete, production-ready configuration file is provided at `nginx/voice-agent-site.conf`.

    **Recommended method (subdomain):**

    a. Copy the provided config to your Nginx sites directory:
    ```bash
    sudo cp nginx/voice-agent-site.conf /etc/nginx/sites-available/voice.yourdomain.com
    ```

    b. Edit the file to set your `server_name` and SSL certificate paths.

    c. Enable the site:
    ```bash
    sudo ln -s /etc/nginx/sites-available/voice.yourdomain.com /etc/nginx/sites-enabled/
    ```

    d. Test and reload Nginx:
    ```bash
    sudo nginx -t && sudo systemctl reload nginx
    ```

5.  **Access the application:**

    Once Nginx is configured, you can access the frontend in your browser at the domain you configured (e.g., `https://voice.yourdomain.com`).

## Configuration

All configuration for the voice agent stack is managed through the `.env` file. See `.env.example` for all available options.

### Changing the LLM Model

To use a different model from the Ollama library (e.g., `mistral`):

1.  Update the `LLM_MODEL_NAME` in your `.env` file:

    ```
    LLM_MODEL_NAME=mistral
    ```

2.  Restart the orchestrator and ollama services:

    ```bash
    docker compose up -d --no-deps ollama orchestrator
    ```

    Ollama will automatically pull the new model on startup.

### Changing the Whisper Model Size

For higher or lower transcription quality (and latency), you can change the Whisper model size. Available models include `tiny.en`, `base.en`, `small.en`, `medium.en`.

1.  Update `WHISPER_MODEL_SIZE` in your `.env` file:

    ```
    WHISPER_MODEL_SIZE=base.en
    ```

2.  Restart the STT service:

    ```bash
    docker compose up -d --no-deps stt
    ```

### Transcript Logging

By default, conversations are not logged to disk. To enable logging:

1.  Set `LOG_TRANSCRIPTS` to `true` in your `.env` file:

    ```
    LOG_TRANSCRIPTS=true
    ```

2.  Restart the orchestrator:

    ```bash
    docker compose restart orchestrator
    ```

Logs will be stored in the `data/logs` directory on your host machine, with one `.jsonl` file per session.

## Resource Usage & Tuning

This stack is designed for a CPU-only environment, but performance will vary based on your hardware.

-   **CPU**: The LLM and STT services are the most CPU-intensive. For an 8-core CPU, the default models (`llama3.1:8b` and `small.en`) should provide a good balance of performance and quality. You can adjust the number of threads for whisper.cpp via the `WHISPER_THREADS` environment variable.

-   **RAM**: The primary consumer of RAM is the Ollama LLM. A quantized `8b` model will typically use 6-8 GB of RAM. Ensure your server has enough memory to run all services comfortably. 32 GB of RAM is recommended.

