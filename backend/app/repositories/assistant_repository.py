"""Owner-scoped persistence for assistant conversations."""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from sqlalchemy.orm import Session, selectinload

from app.models.assistant import AssistantConversation, AssistantMessage


def _iso(value):
    return value.isoformat() if value else None


def _components(raw: str):
    try:
        value = json.loads(raw or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    return value if isinstance(value, list) else []


class AssistantRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_conversation(self, owner: str, title: str = "New conversation") -> AssistantConversation:
        conversation = AssistantConversation(
            id=str(uuid.uuid4()),
            owner_username=str(owner),
            title=(title or "New conversation")[:160],
            context_json="{}",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def get_conversation(self, conversation_id: str, owner: str) -> AssistantConversation | None:
        return (
            self.db.query(AssistantConversation)
            .options(selectinload(AssistantConversation.messages))
            .filter(
                AssistantConversation.id == str(conversation_id),
                AssistantConversation.owner_username == str(owner),
            )
            .first()
        )

    def list_conversations(self, owner: str, limit: int = 50) -> list[AssistantConversation]:
        return (
            self.db.query(AssistantConversation)
            .options(selectinload(AssistantConversation.messages))
            .filter(AssistantConversation.owner_username == str(owner))
            .order_by(AssistantConversation.updated_at.desc())
            .limit(max(1, min(int(limit), 100)))
            .all()
        )

    def delete_conversation(self, conversation: AssistantConversation) -> None:
        self.db.delete(conversation)
        self.db.commit()

    def add_message(self, conversation, role: str, content: str, components=None) -> AssistantMessage:
        message = AssistantMessage(
            conversation_id=conversation.id,
            role=str(role),
            content=str(content or ""),
            components_json=json.dumps(components or [], ensure_ascii=False),
            created_at=datetime.utcnow(),
        )
        self.db.add(message)
        conversation.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(message)
        return message

    def recent_messages(self, conversation, limit: int = 12) -> list[dict]:
        rows = (
            self.db.query(AssistantMessage)
            .filter(AssistantMessage.conversation_id == conversation.id)
            .order_by(AssistantMessage.id.desc())
            .limit(max(1, min(int(limit), 40)))
            .all()
        )
        rows.reverse()
        return [
            {
                "id": row.id,
                "role": row.role,
                "content": row.content,
                "components": _components(row.components_json),
                "created_at": _iso(row.created_at),
            }
            for row in rows
        ]

    def load_context(self, conversation) -> dict:
        try:
            value = json.loads(conversation.context_json or "{}")
        except (TypeError, json.JSONDecodeError):
            return {}
        return value if isinstance(value, dict) else {}

    def save_context(self, conversation, context: dict) -> None:
        bounded = {key: value for key, value in (context or {}).items() if key in {
            "active_ingredient_id",
            "active_ingredient_name",
            "active_unit",
            "last_forecast",
            "last_purchase",
            "last_plan",
            "last_intent",
            "language",
        }}
        conversation.context_json = json.dumps(bounded, ensure_ascii=False)
        conversation.updated_at = datetime.utcnow()
        self.db.commit()

    def rename_from_message(self, conversation, message: str) -> None:
        if conversation.title and conversation.title != "New conversation":
            return
        title = " ".join(str(message or "").split())[:120]
        if not title:
            return
        conversation.title = title
        self.db.commit()

    @staticmethod
    def conversation_summary(conversation) -> dict:
        return {
            "id": conversation.id,
            "title": conversation.title,
            "created_at": _iso(conversation.created_at),
            "updated_at": _iso(conversation.updated_at),
            "message_count": len(conversation.messages or []),
        }

    @staticmethod
    def message_payload(message) -> dict:
        return {
            "id": message.id,
            "role": message.role,
            "content": message.content,
            "components": _components(message.components_json),
            "created_at": _iso(message.created_at),
        }

    def conversation_detail(self, conversation) -> dict:
        messages = self.recent_messages(conversation, limit=40)
        return {
            **self.conversation_summary(conversation),
            "context": self.load_context(conversation),
            "messages": messages,
        }
