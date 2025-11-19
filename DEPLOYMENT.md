# Deployment Guide

This guide provides step-by-step instructions for deploying the Voice Agent Stack to a production VPS.

## Server Requirements

Before deploying, ensure your VPS meets the following requirements:

- **CPU**: 8+ cores (CPU-only, no GPU required)
- **RAM**: 32 GB minimum
- **Disk**: 50 GB+ free space (for models and data)
- **OS**: Ubuntu 22.04 or similar modern Linux distribution
- **Network**: Public IP address and domain name (for HTTPS)

## Initial Server Setup

### 1. Update System Packages

```bash
sudo apt-get update
sudo apt-get upgrade -y
```

### 2. Install Docker

```bash
# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Add your user to the docker group
sudo usermod -aG docker $USER

# Log out and back in for group changes to take effect
```

### 3. Install Docker Compose

```bash
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

### 4. Configure Firewall

```bash
# Allow SSH
sudo ufw allow 22/tcp

# Allow HTTP and HTTPS
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# Enable firewall
sudo ufw enable
```

## Deploying the Application

### 1. Clone the Repository

```bash
cd ~
git clone <repository-url> voice-agent-stack
cd voice-agent-stack
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
nano .env
```

Update the following variables:

- `PUBLIC_URL`: Set to your domain name (e.g., `https://voice.yourdomain.com`)
- `LLM_MODEL_NAME`: Choose your preferred model
- `WHISPER_MODEL_SIZE`: Choose based on your quality/latency requirements
- `SYSTEM_PROMPT`: Customize the assistant's behavior
- `LOG_TRANSCRIPTS`: Set to `true` if you want to log conversations

### 3. Configure DNS

Point your domain name to your VPS's public IP address:

- Create an A record for your domain (e.g., `voice.yourdomain.com`) pointing to your server's IP.
- Wait for DNS propagation (can take up to 48 hours, but usually much faster).

### 4. Launch the Stack

```bash
docker compose up -d
```

This will:
- Build all Docker images
- Download the Ollama model (this can take 10-30 minutes)
- Download the Whisper model
- Start all services

### 5. Monitor the Startup

```bash
# View logs for all services
docker compose logs -f

# View logs for a specific service
docker compose logs -f ollama
docker compose logs -f orchestrator
```

Wait until you see messages indicating that:
- Ollama has successfully pulled the model
- Whisper has downloaded its model
- The orchestrator has passed health checks for all services

### 6. Enable HTTPS with Caddy (Recommended)

The stack includes a Caddy reverse proxy that can automatically obtain and renew SSL certificates from Let's Encrypt.

1. Edit the `nginx/Caddyfile`:

   ```bash
   nano nginx/Caddyfile
   ```

2. Uncomment the production section and replace `{$PUBLIC_URL}` with your actual domain:

   ```
   voice.yourdomain.com {
       reverse_proxy frontend:80
       encode gzip
       # ... rest of config
   }
   ```

3. Start the reverse proxy:

   ```bash
   docker compose --profile production up -d
   ```

Caddy will automatically obtain an SSL certificate from Let's Encrypt.

### 7. Alternative: HTTPS with Nginx

If you prefer to use Nginx instead of Caddy:

1. Install Nginx on the host:

   ```bash
   sudo apt-get install nginx certbot python3-certbot-nginx
   ```

2. Copy the Nginx configuration:

   ```bash
   sudo cp nginx/nginx.conf /etc/nginx/sites-available/voice-agent
   sudo ln -s /etc/nginx/sites-available/voice-agent /etc/nginx/sites-enabled/
   ```

3. Edit the configuration to replace `your-domain.com` with your actual domain.

4. Obtain an SSL certificate:

   ```bash
   sudo certbot --nginx -d voice.yourdomain.com
   ```

5. Restart Nginx:

   ```bash
   sudo systemctl restart nginx
   ```

## Verification

### 1. Check Service Health

```bash
# Check all containers are running
docker compose ps

# Check health status
docker compose ps | grep healthy
```

All services should show as "healthy" after a few minutes.

### 2. Test the Application

1. Open your browser and navigate to your domain (e.g., `https://voice.yourdomain.com`)
2. Click the microphone button and speak
3. You should see your transcript appear
4. The assistant should respond with both text and audio

### 3. Monitor Resource Usage

```bash
# View resource usage
docker stats

# View disk usage
docker system df
```

## Troubleshooting

### Service Won't Start

```bash
# View detailed logs
docker compose logs <service-name>

# Restart a specific service
docker compose restart <service-name>

# Rebuild and restart
docker compose up -d --build <service-name>
```

### Ollama Model Download Fails

If the model download times out or fails:

```bash
# Enter the Ollama container
docker compose exec ollama bash

# Manually pull the model
ollama pull llama3.1:8b

# Exit the container
exit

# Restart the orchestrator
docker compose restart orchestrator
```

### High Latency

If the response time is too slow:

1. **Use a smaller LLM model**: Change `LLM_MODEL_NAME` to a smaller model like `llama3.1:3b`
2. **Use a smaller Whisper model**: Change `WHISPER_MODEL_SIZE` to `base.en` or `tiny.en`
3. **Increase thread count**: Increase `LLM_NUM_THREAD` and `WHISPER_THREADS` if you have more CPU cores
4. **Check CPU usage**: Run `docker stats` to see if any service is maxing out CPU

### Audio Not Playing

1. Check browser console for errors
2. Ensure microphone permissions are granted
3. Try a different browser (Chrome/Edge recommended)
4. Check that the TTS service is healthy: `docker compose logs tts`

## Maintenance

### Updating the Stack

```bash
# Pull latest changes
git pull

# Rebuild and restart
docker compose up -d --build
```

### Viewing Logs

```bash
# All logs
docker compose logs -f

# Specific service
docker compose logs -f orchestrator

# Last 100 lines
docker compose logs --tail=100
```

### Backing Up Data

```bash
# Backup models and logs
tar -czf voice-agent-backup.tar.gz data/

# Copy to a safe location
scp voice-agent-backup.tar.gz user@backup-server:/backups/
```

### Cleaning Up

```bash
# Remove unused images
docker image prune -a

# Remove unused volumes
docker volume prune

# Full cleanup (WARNING: removes all unused Docker resources)
docker system prune -a --volumes
```

## Performance Tuning

### CPU Optimization

The default configuration is optimized for an 8-core CPU. If you have more or fewer cores:

1. Adjust `LLM_NUM_THREAD` in `.env` (typically set to number of cores or slightly less)
2. Adjust `WHISPER_THREADS` similarly
3. Restart services: `docker compose restart`

### Memory Optimization

If you're running low on memory:

1. Use a smaller LLM model (e.g., `llama3.1:3b` instead of `llama3.1:8b`)
2. Reduce `LLM_NUM_CTX` to a smaller value (e.g., `2048`)
3. Monitor memory usage: `docker stats`

### Disk Space Management

Models can take up significant disk space. To manage:

```bash
# Check disk usage
df -h
docker system df

# Remove old Ollama models
docker compose exec ollama ollama rm <old-model-name>

# Clean up Docker
docker system prune -a
```

## Security Considerations

1. **Keep the system updated**: Regularly run `sudo apt-get update && sudo apt-get upgrade`
2. **Use HTTPS**: Always use SSL/TLS in production
3. **Firewall**: Only expose ports 80 and 443 to the public
4. **SSH**: Use key-based authentication and disable password login
5. **Logs**: If enabling transcript logging, ensure logs are stored securely and comply with privacy regulations
6. **Rate Limiting**: Consider adding rate limiting to prevent abuse (can be configured in Caddy or Nginx)

## Support

For issues, questions, or contributions, please refer to the main README.md or open an issue in the repository.
