"""REST + WebSocket-канал ассистента (issue #21).

Паттерн RoketBot webapp.py: WebSocket проверяет cookie-сессию сам (HTTP-
middleware на WS-хендшейк не действует) и отклоняет соединение кодом 1008
до accept. Диалог — запрос-ответ: клиент шлёт {"text": ...}, сервер отвечает
результатом assistant_service.handle_message.

REST-дубль POST /api/assistant/ask используется фронтендом как фолбэк,
если WebSocket недоступен, и тестами.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from .. import db
from ..services import assistant_service, auth_service

router = APIRouter(tags=["assistant"])


def _user(request: Request) -> str:
    auth = getattr(request.state, "auth", None) or {}
    return auth.get("username", "") or "unknown"


class AskRequest(BaseModel):
    text: str


@router.post("/assistant/ask")
def ask(body: AskRequest, request: Request) -> dict:
    """Обработать команду ассистента (навигация / chat_parser / LLM-фолбэк)."""
    with db.make_session() as session:
        return assistant_service.handle_message(session, body.text, user=_user(request))


@router.get("/assistant/ops-log")
def ops_log(limit: int = 200) -> dict:
    """Журнал операций сессии (команды, переходы, ошибки) с логинами."""
    return {"count": len(assistant_service.get_ops_log(limit)), "log": assistant_service.get_ops_log(limit)}


@router.delete("/assistant/ops-log")
def ops_log_clear() -> dict:
    """Очистить журнал операций."""
    return {"ok": True, "cleared": assistant_service.clear_ops_log()}


@router.websocket("/assistant/ws")
async def assistant_ws(websocket: WebSocket):
    """Диалоговый канал: {"text": ...} → ответ ассистента (требует сессию)."""
    if auth_service.get_session(websocket.cookies.get(auth_service.SESSION_COOKIE)) is None:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    user = (auth_service.get_session(websocket.cookies.get(auth_service.SESSION_COOKIE)) or {}).get(
        "username", ""
    ) or "unknown"
    try:
        await websocket.send_text(
            json.dumps(
                {
                    "type": "init",
                    "payload": {
                        "greeting": (
                            "Командный ассистент MORION готов (WebSocket). "
                            "«помощь» — список команд."
                        )
                    },
                },
                ensure_ascii=False,
            )
        )
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw) if raw else {}
            except ValueError:
                data = {}
            text = str(data.get("text") or "").strip()
            if not text:
                await websocket.send_text(
                    json.dumps({"type": "error", "payload": {"detail": "Пустая команда"}}, ensure_ascii=False)
                )
                continue
            with db.make_session() as session:
                result = assistant_service.handle_message(session, text, user=user)
            await websocket.send_text(
                json.dumps({"type": "reply", "payload": result}, ensure_ascii=False)
            )
    except WebSocketDisconnect:
        return
