"""TTS client for Kokoro TTS service."""
import logging
from typing import AsyncIterator
import aiohttp

from config import config

logger = logging.getLogger(__name__)


class KokoroClient:
    """Client for Kokoro TTS HTTP server."""
    
    def __init__(self):
        self.base_url = config.TTS_URL
        self.voice_id = config.TTS_VOICE_ID
        self.session: aiohttp.ClientSession | None = None
    
    async def initialize(self):
        """Initialize the HTTP session."""
        if not self.session:
            self.session = aiohttp.ClientSession()
            logger.info(f"Initialized Kokoro client for {self.base_url}")
    
    async def close(self):
        """Close the HTTP session."""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def synthesize(self, text: str, voice_id: str | None = None) -> bytes | None:
        """
        Synthesize speech from text.
        
        Args:
            text: Text to synthesize
            voice_id: Optional voice ID override
        
        Returns:
            Audio data as bytes (WAV format) or None if synthesis failed
        """
        if not self.session:
            await self.initialize()
        
        if not text.strip():
            return None
        
        url = f"{self.base_url}/synthesize"
        payload = {
            "text": text,
            "voice_id": voice_id or self.voice_id
        }
        
        try:
            async with self.session.post(
                url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                response.raise_for_status()
                
                # Read audio data
                audio_data = await response.read()
                
                if audio_data:
                    logger.debug(f"Synthesized {len(audio_data)} bytes for text: {text[:50]}...")
                    return audio_data
                else:
                    logger.warning("Empty TTS result")
                    return None
        
        except aiohttp.ClientError as e:
            logger.error(f"Kokoro API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in TTS: {e}")
            return None
    
    async def stream_synthesize(self, text: str, voice_id: str | None = None) -> AsyncIterator[bytes]:
        """
        Synthesize speech with streaming output.
        
        Args:
            text: Text to synthesize
            voice_id: Optional voice ID override
        
        Yields:
            Audio data chunks as they become available
        """
        if not self.session:
            await self.initialize()
        
        if not text.strip():
            return
        
        url = f"{self.base_url}/synthesize"
        payload = {
            "text": text,
            "voice_id": voice_id or self.voice_id
        }
        
        try:
            async with self.session.post(
                url,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                response.raise_for_status()
                
                # Stream audio chunks
                async for chunk in response.content.iter_chunked(4096):
                    if chunk:
                        yield chunk
        
        except aiohttp.ClientError as e:
            logger.error(f"Kokoro streaming API error: {e}")
        except Exception as e:
            logger.error(f"Unexpected error in TTS streaming: {e}")
    
    async def health_check(self) -> bool:
        """Check if Kokoro TTS server is available."""
        if not self.session:
            await self.initialize()
        
        try:
            async with self.session.get(
                f"{self.base_url}/health",
                timeout=aiohttp.ClientTimeout(total=5)
            ) as response:
                return response.status == 200
        except:
            # If no health endpoint, try the main endpoint
            try:
                async with self.session.get(
                    self.base_url,
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as response:
                    return response.status in [200, 404, 405]
            except Exception as e:
                logger.error(f"Kokoro health check failed: {e}")
                return False
