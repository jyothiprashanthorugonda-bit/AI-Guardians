"""Authenticated OpenAI dashboard chatbot route."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import client_ip, rate_limiter
from app.db.models import User
from app.db.session import get_db
from app.modules.auth.deps import get_current_user
from app.modules.chat.schemas import ChatRequest, ChatResponse
from app.modules.chat.service import answer_dashboard_chat

chat_router = APIRouter(prefix="/chat", tags=["chat"])


@chat_router.post("", response_model=ChatResponse)
def post_chat(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    rate_limiter.check(
        bucket="dashboard_chat",
        key=client_ip(request),
        max_requests=settings.rate_limit_chat_requests,
        window_seconds=settings.rate_limit_chat_window_seconds,
    )
    return answer_dashboard_chat(
        db=db,
        user=current_user,
        message=payload.message,
        history=payload.history,
        settings=settings,
    )
