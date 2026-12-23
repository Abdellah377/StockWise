from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.ai.assistant.agent import chat
from app.ai.errors import IntegrationError
from app.core.security import AdminPrincipal, require_admin
from app.database import get_db
from app.repositories.assistant_repository import AssistantRepository
from app.schemas.assistant_schema import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantConversationDetail,
    AssistantConversationList,
)

router = APIRouter()


@router.post("/chat", response_model=AssistantChatResponse)
def assistant_chat(
    payload: AssistantChatRequest,
    db: Session = Depends(get_db),
    principal: AdminPrincipal = Depends(require_admin),
):
    try:
        return chat(db, payload.message, payload.conversation_id, owner=principal.username)
    except IntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/conversations", response_model=AssistantConversationList)
def list_conversations(
    db: Session = Depends(get_db),
    principal: AdminPrincipal = Depends(require_admin),
):
    repo = AssistantRepository(db)
    rows = repo.list_conversations(principal.username)
    return {"conversations": [repo.conversation_summary(row) for row in rows]}


@router.get("/conversations/{conversation_id}", response_model=AssistantConversationDetail)
def get_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    principal: AdminPrincipal = Depends(require_admin),
):
    repo = AssistantRepository(db)
    conversation = repo.get_conversation(conversation_id, principal.username)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return repo.conversation_detail(conversation)


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    principal: AdminPrincipal = Depends(require_admin),
):
    repo = AssistantRepository(db)
    conversation = repo.get_conversation(conversation_id, principal.username)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    repo.delete_conversation(conversation)
    return Response(status_code=204)
