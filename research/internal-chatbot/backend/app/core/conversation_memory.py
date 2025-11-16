"""
Conversation Memory System for maintaining chat context and state.

This module manages conversation history, context, and state across
multiple chat turns to enable intelligent multi-step interactions.
"""

from typing import Dict, Optional, List
from datetime import datetime, timedelta
from uuid import uuid4
from app.config import settings
from app.utils.logger import setup_logger
from app.models.schemas import ConversationContext, ConversationMessage

logger = setup_logger(__name__)


class ConversationMemoryManager:
    """
    Manages conversation context and history in memory.

    Supports:
    - Multi-turn conversations
    - Context tracking (templates, fields, etc.)
    - Session timeout management
    - Conversation state persistence
    """

    def __init__(self):
        """Initialize conversation storage."""
        # In-memory storage: conversation_id -> ConversationContext
        self.conversations: Dict[str, ConversationContext] = {}

        # Cleanup interval
        self.timeout_minutes = settings.conversation_timeout_minutes
        self.max_history = settings.max_conversation_history

        logger.info("Conversation memory manager initialized")

    def create_conversation(self, user_email: Optional[str] = None) -> ConversationContext:
        """
        Create a new conversation context.

        Args:
            user_email: Optional user email

        Returns:
            New ConversationContext
        """
        conversation = ConversationContext(
            conversation_id=str(uuid4()),
            user_email=user_email
        )

        self.conversations[conversation.conversation_id] = conversation
        logger.info(f"Created new conversation: {conversation.conversation_id}")

        return conversation

    def get_conversation(self, conversation_id: str) -> Optional[ConversationContext]:
        """
        Retrieve conversation by ID.

        Args:
            conversation_id: Conversation identifier

        Returns:
            ConversationContext if found and not expired, None otherwise
        """
        if conversation_id not in self.conversations:
            logger.warning(f"Conversation not found: {conversation_id}")
            return None

        conversation = self.conversations[conversation_id]

        # Check if conversation has timed out
        timeout_delta = timedelta(minutes=self.timeout_minutes)
        if datetime.now() - conversation.last_activity_at > timeout_delta:
            logger.info(f"Conversation timed out: {conversation_id}")
            self.delete_conversation(conversation_id)
            return None

        return conversation

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        metadata: Optional[Dict] = None
    ) -> bool:
        """
        Add a message to conversation history.

        Args:
            conversation_id: Conversation identifier
            role: Message role (user/assistant/system)
            content: Message content
            metadata: Optional metadata

        Returns:
            bool: True if successful
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            logger.warning(f"Cannot add message to non-existent conversation: {conversation_id}")
            return False

        # Create message
        message = ConversationMessage(
            role=role,
            content=content,
            metadata=metadata
        )

        # Add to history
        conversation.messages.append(message)

        # Trim history if too long
        if len(conversation.messages) > self.max_history:
            # Keep system messages and recent messages
            system_messages = [m for m in conversation.messages if m.role == "system"]
            recent_messages = [m for m in conversation.messages if m.role != "system"][-self.max_history:]
            conversation.messages = system_messages + recent_messages

        # Update activity timestamp
        conversation.last_activity_at = datetime.now()

        logger.debug(f"Added {role} message to conversation {conversation_id}")
        return True

    def update_context(
        self,
        conversation_id: str,
        intent: Optional[str] = None,
        template_id: Optional[str] = None,
        fields: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Update conversation context data.

        Args:
            conversation_id: Conversation identifier
            intent: Current user intent
            template_id: Selected template ID
            fields: Collected field values

        Returns:
            bool: True if successful
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return False

        # Update context
        if intent is not None:
            conversation.current_intent = intent

        if template_id is not None:
            conversation.current_template_id = template_id

        if fields is not None:
            conversation.collected_fields.update(fields)

        # Update activity timestamp
        conversation.last_activity_at = datetime.now()

        logger.debug(f"Updated context for conversation {conversation_id}")
        return True

    def get_field_value(self, conversation_id: str, field_name: str) -> Optional[str]:
        """
        Get a collected field value from conversation context.

        Args:
            conversation_id: Conversation identifier
            field_name: Field name to retrieve

        Returns:
            Field value if exists, None otherwise
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return None

        return conversation.collected_fields.get(field_name)

    def get_all_fields(self, conversation_id: str) -> Dict[str, str]:
        """
        Get all collected field values.

        Args:
            conversation_id: Conversation identifier

        Returns:
            Dictionary of field name -> value
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return {}

        return conversation.collected_fields.copy()

    def clear_fields(self, conversation_id: str) -> bool:
        """
        Clear all collected fields.

        Args:
            conversation_id: Conversation identifier

        Returns:
            bool: True if successful
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return False

        conversation.collected_fields.clear()
        logger.debug(f"Cleared fields for conversation {conversation_id}")
        return True

    def get_conversation_history(
        self,
        conversation_id: str,
        limit: Optional[int] = None
    ) -> List[ConversationMessage]:
        """
        Get conversation message history.

        Args:
            conversation_id: Conversation identifier
            limit: Optional limit on number of messages

        Returns:
            List of ConversationMessage objects
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return []

        messages = conversation.messages

        if limit is not None:
            messages = messages[-limit:]

        return messages

    def format_history_for_llm(
        self,
        conversation_id: str,
        limit: Optional[int] = None
    ) -> List[Dict[str, str]]:
        """
        Format conversation history for LLM API.

        Args:
            conversation_id: Conversation identifier
            limit: Optional limit on number of messages

        Returns:
            List of message dictionaries for OpenAI API
        """
        messages = self.get_conversation_history(conversation_id, limit)

        return [
            {
                "role": msg.role,
                "content": msg.content
            }
            for msg in messages
        ]

    def reset_conversation(self, conversation_id: str) -> bool:
        """
        Reset conversation state while keeping the ID.

        Args:
            conversation_id: Conversation identifier

        Returns:
            bool: True if successful
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return False

        # Keep only the conversation ID and user email
        user_email = conversation.user_email

        # Reset all other fields
        conversation.messages.clear()
        conversation.current_intent = None
        conversation.current_template_id = None
        conversation.collected_fields.clear()
        conversation.last_activity_at = datetime.now()

        logger.info(f"Reset conversation: {conversation_id}")
        return True

    def delete_conversation(self, conversation_id: str) -> bool:
        """
        Delete a conversation from memory.

        Args:
            conversation_id: Conversation identifier

        Returns:
            bool: True if successful
        """
        if conversation_id in self.conversations:
            del self.conversations[conversation_id]
            logger.info(f"Deleted conversation: {conversation_id}")
            return True

        return False

    def cleanup_expired_conversations(self) -> int:
        """
        Clean up expired conversations based on timeout.

        Returns:
            Number of conversations cleaned up
        """
        timeout_delta = timedelta(minutes=self.timeout_minutes)
        now = datetime.now()

        expired_ids = [
            conv_id
            for conv_id, conv in self.conversations.items()
            if now - conv.last_activity_at > timeout_delta
        ]

        for conv_id in expired_ids:
            self.delete_conversation(conv_id)

        if expired_ids:
            logger.info(f"Cleaned up {len(expired_ids)} expired conversations")

        return len(expired_ids)

    def get_active_conversations_count(self) -> int:
        """
        Get count of active conversations.

        Returns:
            Number of active conversations
        """
        return len(self.conversations)

    def get_conversation_summary(self, conversation_id: str) -> Optional[Dict]:
        """
        Get a summary of conversation state.

        Args:
            conversation_id: Conversation identifier

        Returns:
            Dictionary with conversation summary
        """
        conversation = self.get_conversation(conversation_id)
        if not conversation:
            return None

        return {
            "conversation_id": conversation.conversation_id,
            "user_email": conversation.user_email,
            "message_count": len(conversation.messages),
            "current_intent": conversation.current_intent,
            "current_template_id": conversation.current_template_id,
            "collected_fields_count": len(conversation.collected_fields),
            "created_at": conversation.created_at.isoformat(),
            "last_activity_at": conversation.last_activity_at.isoformat()
        }


# Global instance
conversation_manager = ConversationMemoryManager()
