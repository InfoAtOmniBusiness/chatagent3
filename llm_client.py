"""LLM client for Ollama chat API with streaming support."""
import json
import logging
from typing import AsyncIterator, Dict, List
import aiohttp

from config import config

logger = logging.getLogger(__name__)


class ChatMessage:
    """Represents a chat message."""
    
    def __init__(self, role: str, content: str):
        self.role = role
        self.content = content
    
    def to_dict(self) -> Dict[str, str]:
        return {"role": self.role, "content": self.content}


class OllamaClient:
    """Client for Ollama chat API with streaming."""
    
    def __init__(self):
        self.base_url = config.LLM_BASE_URL
        self.model = config.LLM_MODEL_NAME
        self.temperature = config.LLM_TEMPERATURE
        self.num_ctx = config.LLM_NUM_CTX
        self.session: aiohttp.ClientSession | None = None
    
    async def initialize(self):
        """Initialize the HTTP session."""
        if not self.session:
            self.session = aiohttp.ClientSession()
            logger.info(f"Initialized Ollama client for {self.base_url}")
    
    async def close(self):
        """Close the HTTP session."""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def stream_reply(self, messages: List[ChatMessage]) -> AsyncIterator[str]:
        """
        Stream a reply from Ollama chat API.
        
        Args:
            messages: List of chat messages (system, user, assistant turns)
        
        Yields:
            Text chunks as they arrive from the LLM
        """
        if not self.session:
            await self.initialize()
        
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": [msg.to_dict() for msg in messages],
            "stream": True,
            "options": {
                "temperature": self.temperature,
                "num_ctx": self.num_ctx,
            }
        }
        
        logger.debug(f"Sending chat request to Ollama: {len(messages)} messages")
        
        try:
            async with self.session.post(url, json=payload) as response:
                response.raise_for_status()
                
                async for line in response.content:
                    if not line:
                        continue
                    
                    try:
                        data = json.loads(line)
                        
                        # Extract content from the message
                        if "message" in data and "content" in data["message"]:
                            content = data["message"]["content"]
                            if content:
                                yield content
                        
                        # Check if done
                        if data.get("done", False):
                            logger.debug("Ollama stream completed")
                            break
                    
                    except json.JSONDecodeError as e:
                        logger.warning(f"Failed to parse Ollama response line: {e}")
                        continue
        
        except aiohttp.ClientError as e:
            logger.error(f"Ollama API error: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error in Ollama streaming: {e}")
            raise
    
    async def health_check(self) -> bool:
        """Check if Ollama is available."""
        if not self.session:
            await self.initialize()
        
        try:
            url = f"{self.base_url}/api/tags"
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                return response.status == 200
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            return False
