"""Persistent assistant conversations and messages.

Conversations are owned by the authenticated manager. Messages store the
validated assistant payload (text and structured components) but never prompt
internals, model reasoning or provider credentials.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.type_helpers import database_datetime


class AssistantConversation(Base):
    __tablename__ = "assistant_conversations"

    id = Column(String(36), primary_key=True)
    owner_username = Column(String(120), nullable=False, index=True)
    title = Column(String(160), nullable=False, default="New conversation")
    context_json = Column(Text, nullable=False, default="{}")
    created_at = Column(database_datetime(), default=datetime.utcnow)
    updated_at = Column(database_datetime(), default=datetime.utcnow, index=True)

    messages = relationship(
        "AssistantMessage",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="AssistantMessage.id",
    )


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(
        String(36),
        ForeignKey("assistant_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False, default="")
    components_json = Column(Text, nullable=False, default="[]")
    created_at = Column(database_datetime(), default=datetime.utcnow)

    conversation = relationship("AssistantConversation", back_populates="messages")
