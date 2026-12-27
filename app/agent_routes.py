from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.responses import StreamingResponse
import json
from sqlalchemy.orm import Session

from app.agent_service import (
    AgentService,
    AgentServiceError,
    AgentProviderError,
    is_explicit_order_confirmation,
)
from app.auth import get_current_user, security
from app.database import get_db
from app.models import User
from app.schemas import AgentChatRequest, AgentChatResponse


router = APIRouter(prefix="/api/agent", tags=["AI Agent"])


@router.post("/chat/stream")
async def agent_chat_stream(
    data: AgentChatRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    explicit_confirmation = (
        not data.retry and is_explicit_order_confirmation(data.message)
    )

    async def stream():
        try:
            service = AgentService(db, current_user, credentials.credentials)
            response = await service.chat(
                conversation_id=data.conversation_id,
                message=data.message,
                explicit_confirmation=explicit_confirmation,
                retry=data.retry,
            )
            for tool in response.get("tool_calls", []):
                yield f"data: {json.dumps({'type': 'tool', 'tool': tool}, ensure_ascii=False)}\n\n"
            words = str(response.get("reply", "")).split(" ")
            for index, word in enumerate(words):
                chunk = word if index == 0 else f" {word}"
                yield f"data: {json.dumps({'type': 'token', 'text': chunk}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'response': response}, ensure_ascii=False)}\n\n"
        except AgentProviderError as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc), 'retry_after_seconds': exc.retry_after_seconds, 'conversation_id': exc.conversation_id, 'retry_allowed': exc.retry_allowed}, ensure_ascii=False)}\n\n"
        except AgentServiceError as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc), 'retry_allowed': False}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/chat", response_model=AgentChatResponse)
async def agent_chat(
    data: AgentChatRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    explicit_confirmation = (
        not data.retry and is_explicit_order_confirmation(data.message)
    )

    try:
        service = AgentService(db, current_user, credentials.credentials)
        return await service.chat(
            conversation_id=data.conversation_id,
            message=data.message,
            explicit_confirmation=explicit_confirmation,
            retry=data.retry,
        )
    except AgentProviderError as exc:
        headers = (
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds
            else None
        )
        raise HTTPException(
            status_code=503,
            detail=str(exc),
            headers=headers,
        ) from exc
    except AgentServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
