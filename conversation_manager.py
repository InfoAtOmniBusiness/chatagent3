"""Conversation state management for voice agent sessions."""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List
from llm_client import ChatMessage
from config import config

logger = logging.getLogger(__name__)


class ConversationManager:
    """Manages conversation history and context for a single session."""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.messages: List[ChatMessage] = []
        self.created_at = datetime.now()
        
        # Initialize with system prompt
        self.messages.append(ChatMessage("system", config.SYSTEM_PROMPT))
        
        logger.info(f"Created conversation manager for session {session_id}")
    
    def add_user_message(self, text: str):
        """Add a user message to the conversation."""
        self.messages.append(ChatMessage("user", text))
        logger.debug(f"[{self.session_id}] User: {text}")
        
        # Trim context if needed
        self._trim_context()
        
        # Log if enabled
        if config.LOG_TRANSCRIPTS:
            self._log_message("user", text)
    
    def add_assistant_message(self, text: str):
        """Add an assistant message to the conversation."""
        self.messages.append(ChatMessage("assistant", text))
        logger.debug(f"[{self.session_id}] Assistant: {text}")
        
        # Log if enabled
        if config.LOG_TRANSCRIPTS:
            self._log_message("assistant", text)
    
    def get_messages(self) -> List[ChatMessage]:
        """Get all messages in the conversation."""
        return self.messages
    
    def _trim_context(self):
        """
        Trim old messages to stay within context window.
        Keep system prompt and most recent messages.
        """
        # Rough token estimation: ~4 chars per token
        max_tokens = config.LLM_NUM_CTX
        estimated_tokens = 0
        
        # Always keep system prompt (first message)
        system_prompt = self.messages[0]
        messages_to_keep = [system_prompt]
        
        # Count tokens from most recent messages backward
        for msg in reversed(self.messages[1:]):
            msg_tokens = len(msg.content) // 4
            if estimated_tokens + msg_tokens > max_tokens * 0.8:  # Use 80% of context
                break
            messages_to_keep.insert(1, msg)  # Insert after system prompt
            estimated_tokens += msg_tokens
        
        if len(messages_to_keep) < len(self.messages):
            removed = len(self.messages) - len(messages_to_keep)
            logger.info(f"[{self.session_id}] Trimmed {removed} old messages to fit context")
            self.messages = messages_to_keep
    
    def _log_message(self, role: str, text: str):
        """Log a message to disk if transcript logging is enabled."""
        try:
            log_dir = Path(config.LOG_DIR)
            log_dir.mkdir(parents=True, exist_ok=True)
            
            log_file = log_dir / f"{self.session_id}.jsonl"
            
            entry = {
                "timestamp": datetime.now().isoformat(),
                "session_id": self.session_id,
                "role": role,
                "content": text
            }
            
            with open(log_file, "a") as f:
                f.write(json.dumps(entry) + "\n")
        
        except Exception as e:
            logger.error(f"Failed to log message: {e}")
    
    def get_summary(self) -> dict:
        """Get a summary of the conversation state."""
        return {
            "session_id": self.session_id,
            "created_at": self.created_at.isoformat(),
            "message_count": len(self.messages),
            "last_message": self.messages[-1].to_dict() if len(self.messages) > 1 else None
        }
