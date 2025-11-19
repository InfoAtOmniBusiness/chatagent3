"""Audio processing utilities."""
import io
import struct
import wave
import logging

logger = logging.getLogger(__name__)


def create_wav_header(sample_rate: int = 16000, channels: int = 1, bits_per_sample: int = 16) -> bytes:
    """
    Create a WAV file header.
    
    Args:
        sample_rate: Audio sample rate in Hz
        channels: Number of audio channels
        bits_per_sample: Bits per sample (8 or 16)
    
    Returns:
        WAV header bytes
    """
    byte_rate = sample_rate * channels * bits_per_sample // 8
    block_align = channels * bits_per_sample // 8
    
    header = io.BytesIO()
    header.write(b'RIFF')
    header.write(struct.pack('<I', 0))  # Placeholder for file size
    header.write(b'WAVE')
    header.write(b'fmt ')
    header.write(struct.pack('<I', 16))  # fmt chunk size
    header.write(struct.pack('<H', 1))   # PCM format
    header.write(struct.pack('<H', channels))
    header.write(struct.pack('<I', sample_rate))
    header.write(struct.pack('<I', byte_rate))
    header.write(struct.pack('<H', block_align))
    header.write(struct.pack('<H', bits_per_sample))
    header.write(b'data')
    header.write(struct.pack('<I', 0))  # Placeholder for data size
    
    return header.getvalue()


def pcm_to_wav(pcm_data: bytes, sample_rate: int = 16000, channels: int = 1, bits_per_sample: int = 16) -> bytes:
    """
    Convert raw PCM data to WAV format.
    
    Args:
        pcm_data: Raw PCM audio data
        sample_rate: Audio sample rate in Hz
        channels: Number of audio channels
        bits_per_sample: Bits per sample (8 or 16)
    
    Returns:
        Complete WAV file as bytes
    """
    wav_io = io.BytesIO()
    
    with wave.open(wav_io, 'wb') as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(bits_per_sample // 8)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm_data)
    
    return wav_io.getvalue()


def split_into_sentences(text: str) -> list[str]:
    """
    Split text into sentences for chunked TTS processing.
    
    Args:
        text: Input text
    
    Returns:
        List of sentences
    """
    import re
    
    # Simple sentence splitting on common punctuation
    sentences = re.split(r'([.!?]+\s+)', text)
    
    # Recombine sentences with their punctuation
    result = []
    current = ""
    
    for i, part in enumerate(sentences):
        current += part
        
        # If this is punctuation or the last part, save the sentence
        if i % 2 == 1 or i == len(sentences) - 1:
            if current.strip():
                result.append(current.strip())
            current = ""
    
    return result if result else [text]


def estimate_audio_duration(audio_data: bytes, sample_rate: int = 16000, channels: int = 1, bits_per_sample: int = 16) -> float:
    """
    Estimate the duration of audio data in seconds.
    
    Args:
        audio_data: Raw audio bytes
        sample_rate: Audio sample rate in Hz
        channels: Number of audio channels
        bits_per_sample: Bits per sample
    
    Returns:
        Duration in seconds
    """
    bytes_per_sample = bits_per_sample // 8
    bytes_per_frame = channels * bytes_per_sample
    num_frames = len(audio_data) // bytes_per_frame
    
    return num_frames / sample_rate
