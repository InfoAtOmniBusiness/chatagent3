# Nginx Integration Guide

This guide explains how to integrate the Voice Agent Stack with your existing Nginx server.

## Overview

The Voice Agent Stack runs entirely in Docker containers that expose services only on `localhost` (127.0.0.1). Your existing Nginx server will proxy requests to these local services. This approach ensures that:

- Your existing services on ports 80 and 443 are not affected
- The voice agent services are not directly exposed to the internet
- All traffic goes through your existing Nginx with its SSL configuration
- You can use either a subdomain or a subpath for the voice agent

## Port Mapping

The Docker Compose stack exposes these services on localhost only:

| Service | Local Port | Purpose |
|---------|-----------|---------|
| Frontend | 8080 | Web UI (static files) |
| Orchestrator | 8000 | WebSocket API |
| Ollama | 11434 | LLM API (internal only) |
| Whisper | 8001 | STT API (internal only) |
| Kokoro | 8002 | TTS API (internal only) |

## Setup Options

You have two options for exposing the voice agent through your existing Nginx:

### Option 1: Subdomain (Recommended)

Use a subdomain like `voice.yourdomain.com`. This is the cleanest approach and avoids any path conflicts.

**Step 1: Create DNS Record**

Add an A record for your subdomain pointing to your server's IP:
```
voice.yourdomain.com  →  YOUR_SERVER_IP
```

**Step 2: Add Nginx Configuration**

Copy the provided configuration:
```bash
sudo cp nginx/voice-agent-site.conf /etc/nginx/sites-available/voice.yourdomain.com
```

Edit the file to set your domain name:
```bash
sudo nano /etc/nginx/sites-available/voice.yourdomain.com
```

Change `voice.yourdomain.com` to your actual subdomain.

**Step 3: Get SSL Certificate**

If you're using Let's Encrypt with certbot:
```bash
sudo certbot --nginx -d voice.yourdomain.com
```

This will automatically obtain and configure the SSL certificate.

**Step 4: Enable the Site**

```bash
sudo ln -s /etc/nginx/sites-available/voice.yourdomain.com /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

**Step 5: Access the Application**

Open `https://voice.yourdomain.com` in your browser.

### Option 2: Subpath

Use a path on your existing domain like `yourdomain.com/voice/`.

**Step 1: Add Location Blocks**

Edit your existing Nginx site configuration:
```bash
sudo nano /etc/nginx/sites-available/your-existing-site
```

Add these location blocks inside your existing `server` block:

```nginx
# Voice Agent frontend
location /voice/ {
    proxy_pass http://127.0.0.1:8080/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

# Voice Agent WebSocket
location /voice/ws {
    proxy_pass http://127.0.0.1:8000/ws;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
}
```

**Step 2: Test and Reload**

```bash
sudo nginx -t
sudo systemctl reload nginx
```

**Step 3: Access the Application**

Open `https://yourdomain.com/voice/` in your browser.

## Configuration Details

### WebSocket Proxying

The WebSocket connection is critical for real-time audio streaming. The Nginx configuration includes:

```nginx
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
```

These headers tell Nginx to upgrade the HTTP connection to WebSocket.

### Timeouts

Long-lived WebSocket connections need extended timeouts:

```nginx
proxy_read_timeout 3600s;
proxy_send_timeout 3600s;
```

This allows connections to stay open for up to 1 hour without activity.

### Security Headers

The provided configuration includes recommended security headers:

```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header X-Content-Type-Options "nosniff" always;
add_header X-XSS-Protection "1; mode=block" always;
```

## Verification

### Check Docker Services

```bash
docker compose ps
```

All services should show as "healthy".

### Check Nginx Configuration

```bash
sudo nginx -t
```

Should return "syntax is ok" and "test is successful".

### Check Nginx Logs

```bash
sudo tail -f /var/log/nginx/voice-agent-access.log
sudo tail -f /var/log/nginx/voice-agent-error.log
```

### Test the Application

1. Open your browser to the configured URL
2. Open browser console (F12)
3. Click the microphone button
4. Check for WebSocket connection in the console
5. Speak and verify the transcript appears

## Troubleshooting

### WebSocket Connection Fails

**Symptom**: Browser console shows "WebSocket connection failed"

**Solutions**:
1. Check that the orchestrator is running: `docker compose ps orchestrator`
2. Verify the proxy is working: `curl http://127.0.0.1:8000/health`
3. Check Nginx error logs: `sudo tail -f /var/log/nginx/error.log`
4. Ensure WebSocket upgrade headers are present in Nginx config

### 502 Bad Gateway

**Symptom**: Nginx returns 502 error

**Solutions**:
1. Check that Docker services are running: `docker compose ps`
2. Verify services are healthy: `docker compose logs orchestrator`
3. Check that ports are listening: `sudo netstat -tlnp | grep -E '8000|8080'`
4. Restart the stack: `docker compose restart`

### SSL Certificate Issues

**Symptom**: Browser shows SSL error

**Solutions**:
1. Verify certificate paths in Nginx config
2. Check certificate validity: `sudo certbot certificates`
3. Renew if needed: `sudo certbot renew`
4. Reload Nginx: `sudo systemctl reload nginx`

### Audio Not Playing

**Symptom**: Transcript works but no audio

**Solutions**:
1. Check browser console for errors
2. Verify microphone permissions are granted
3. Try a different browser (Chrome/Edge recommended)
4. Check TTS service: `docker compose logs tts`

## Performance Considerations

### Nginx Worker Connections

If you expect many concurrent users, increase worker connections:

```nginx
events {
    worker_connections 2048;
}
```

### Proxy Buffering

For better streaming performance, you may want to disable proxy buffering for the WebSocket endpoint:

```nginx
location /voice/ws {
    proxy_buffering off;
    # ... rest of config
}
```

### Rate Limiting

To prevent abuse, consider adding rate limiting:

```nginx
# In http block
limit_req_zone $binary_remote_addr zone=voiceagent:10m rate=10r/s;

# In location block
location /voice/ {
    limit_req zone=voiceagent burst=20;
    # ... rest of config
}
```

## Firewall Configuration

Ensure your firewall allows traffic on ports 80 and 443:

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw status
```

The Docker services on localhost ports do not need firewall rules as they're not exposed externally.

## Monitoring

### Nginx Status

Check if Nginx is running:
```bash
sudo systemctl status nginx
```

### Docker Services Status

Check all voice agent services:
```bash
docker compose ps
docker compose logs -f
```

### Resource Usage

Monitor Docker resource usage:
```bash
docker stats
```

### Connection Count

Check active connections to the voice agent:
```bash
sudo netstat -an | grep :8000 | wc -l
```

## Maintenance

### Updating the Voice Agent

```bash
cd voice-agent-stack
git pull
docker compose up -d --build
```

### Restarting Nginx

```bash
sudo systemctl restart nginx
```

### Viewing Logs

Nginx logs:
```bash
sudo tail -f /var/log/nginx/voice-agent-access.log
```

Docker logs:
```bash
docker compose logs -f orchestrator
```

## Security Best Practices

1. **Keep Nginx Updated**: Regularly update Nginx to get security patches
   ```bash
   sudo apt update && sudo apt upgrade nginx
   ```

2. **Use Strong SSL Configuration**: The provided config uses modern TLS versions and ciphers

3. **Limit Access**: Consider IP whitelisting if the voice agent is for internal use only
   ```nginx
   location /voice/ {
       allow 192.168.1.0/24;
       deny all;
       # ... rest of config
   }
   ```

4. **Monitor Logs**: Regularly check logs for suspicious activity

5. **Enable Fail2ban**: Protect against brute force attacks
   ```bash
   sudo apt install fail2ban
   ```

## Support

If you encounter issues:

1. Check the logs (both Nginx and Docker)
2. Verify all services are healthy
3. Test connectivity to localhost ports
4. Review the Nginx configuration syntax
5. Consult the main README.md and ARCHITECTURE.md for more details
