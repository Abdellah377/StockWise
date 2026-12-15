from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.assistant.agent import chat
from app.ai.errors import IntegrationError
from app.database import get_db
from app.schemas.assistant_schema import AssistantChatRequest, AssistantChatResponse

router = APIRouter()


@router.post("/chat", response_model=AssistantChatResponse)
def assistant_chat(payload: AssistantChatRequest, db: Session = Depends(get_db)):
    try:
        return chat(db, payload.message, payload.conversation_id)
    except IntegrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
