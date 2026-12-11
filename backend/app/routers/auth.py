"""Авторизация: вход по паролю/штрихкоду, сессия в cookie, выход."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response

from .. import db
from ..schemas import LoginRequest
from ..services import auth_service
from ..services.auth_service import SESSION_COOKIE

router = APIRouter(prefix="/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.get("/users")
def users() -> dict:
    """Список логинов для комбобокса входа (как в Authorization/Login.py DashBoard_New).

    Публичный эндпоинт: отдаёт только имя/ФИО/роль, без паролей и штрихкодов.
    """
    try:
        from ..models import User

        with db.make_session() as session:
            rows = session.query(User).order_by(User.name).all()
            return {
                "ok": True,
                "users": [
                    {"name": u.name, "displayName": u.display_name(), "role": u.role or ""}
                    for u in rows
                ],
            }
    except Exception as exc:  # noqa: BLE001 — БД может быть недоступна на экране входа
        return {"ok": False, "users": [], "notice": str(exc)}


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response) -> dict:
    """Вход по логину/паролю или по штрихкоду; cookie-сессия HttpOnly."""
    if not auth_service.login_allowed(_client_ip(request)):
        raise HTTPException(status_code=429, detail="Слишком много попыток входа — подождите минуту")

    if body.barcode:
        result = auth_service.authenticate_barcode(body.barcode)
    else:
        if body.password is None:
            raise HTTPException(status_code=400, detail="Укажите пароль (или штрихкод)")
        # пустой логин допустим: в режиме фолбэка это локальный доступ (RoketBot)
        result = auth_service.authenticate(body.username or "", body.password)

    if not result.get("ok"):
        raise HTTPException(status_code=401, detail=result.get("error", "Отказано в доступе"))

    token = auth_service.create_session(result["user"])
    auth_service.set_session_cookie(response, token)
    return {"ok": True, "user": result["user"]}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    auth_service.drop_session(request.cookies.get(SESSION_COOKIE))
    auth_service.clear_session_cookie(response)
    return {"ok": True}


@router.get("/me")
def me(request: Request) -> dict:
    """Текущий пользователь по cookie-сессии (для восстановления состояния при загрузке)."""
    session = auth_service.session_from_request(request)
    if session is None:
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    return {"ok": True, "user": session["user"]}
