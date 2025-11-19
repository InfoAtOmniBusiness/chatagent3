"""STT client for whisper.cpp server."""
import logging
from typing import Optional
import aiohttp
import io

from config import config

logger = logging.getLogger(__name__)


class WhisperClient:
    """Client for whisper.cpp HTTP server."""
    
    def __init__(self):
        self.base_url = config.WHISPER_URL
        self.session: aiohttp.ClientSession | None = None
    
    async def initialize(self):
        """Initialize the HTTP session."""
        if not self.session:
            self.session = aiohttp.ClientSession()
            logger.info(f"Initialized Whisper client for {self.base_url}")
    
    async def close(self):
        """Close the HTTP session."""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def transcribe(self, audio_data: bytes) -> Optional[str]:
        """
        Transcribe audio data to text.
        
        Args:
            audio_data: Raw audio bytes (16kHz, mono, WAV format)
        
        Returns:
            Transcribed text or None if transcription failed
        """
        if not self.session:
            await self.initialize()
        
        url = f"{self.base_url}/inference"
        
        # Create form data with audio file
        data = aiohttp.FormData()
        data.add_field(
            'file',
            io.BytesIO(audio_data),
            filename='audio.wav',
            content_type='audio/wav'
        )
        
        try:
            async with self.session.post(url, data=data, timeout=aiohttp.ClientTimeout(total=30)) as response:
                response.raise_for_status()
                result = await response.json()
                
                # Extract text from response
                text = result.get("text", "").strip()
                
                if text:
                    logger.debug(f"Transcribed: {text}")
                    return text
                else:
                    logger.warning("Empty transcription result")
                    return None
        
        except aiohttp.ClientError as e:
            logger.error(f"Whisper API error: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in transcription: {e}")
            return None
    
    async def health_check(self) -> bool:
        """Check if Whisper server is available."""
        if not self.session:
            await self.initialize()
        
        try:
            # Some whisper.cpp servers have a health endpoint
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
                    return response.status in [200, 404, 405]  # Any response means it's up
            except Exception as e:
                logger.error(f"Whisper health check failed: {e}")
                return False
