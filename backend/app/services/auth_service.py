"""Сервис авторизации.

Порт RoketBot auth_service.py с адаптацией под DashBoard_New:
- вход по логину/паролю из таблицы `users`: bcrypt (веб-пользователи) и
  совместимость с легаси DashBoard_New (plaintext, MD5/SHA-1/SHA-256 hex);
- вход по штрихкоду: точное совпадение BarCodeData (Authorization/Login.py
  is_barCode_exist);
- фолбэк по паролю WEB_UI_PASSWORD из .env, когда БД недоступна;
- сессии в памяти процесса: токен token_urlsafe(32) в HttpOnly cookie;
- ограничение попыток входа (по умолчанию 8/мин/IP).
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import time

import bcrypt
from fastapi import Request

from .. import db
from ..config import SETTINGS, session_ttl_seconds
from ..models import User

log = logging.getLogger("dashboard.auth")

SESSION_COOKIE = "dw_session"

_sessions: dict[str, dict] = {}
_login_attempts: dict[str, list[float]] = {}


def login_allowed(ip: str) -> bool:
    """Не более LOGIN_MAX_PER_MINUTE попыток входа за 60 секунд с одного IP."""
    limit = max(1, SETTINGS.login_max_per_minute)
    now = time.time()
    stamps = [t for t in _login_attempts.get(ip, []) if now - t < 60.0]
    if len(stamps) >= limit:
        _login_attempts[ip] = stamps
        return False
    stamps.append(now)
    _login_attempts[ip] = stamps
    return True


def _verify_password(stored: str, given: str) -> bool:
    """Проверка пароля: bcrypt / plaintext / MD5 / SHA-1 / SHA-256 hex."""
    stored = str(stored or "")
    if not stored.strip():
        return False
    # 1) bcrypt-хэш (веб-пользователи, $2b$...)
    if stored.startswith("$2") and len(stored) == 60:
        try:
            return bcrypt.checkpw(given.encode("utf-8"), stored.encode("utf-8"))
        except ValueError:
            return False
    # 2) plaintext (легаси DashBoard_New: пароль хранится открытым текстом)
    if secrets.compare_digest(stored.encode("utf-8"), given.encode("utf-8")):
        return True
    # 3) hex-хэш MD5 / SHA-1 / SHA-256
    h = stored.strip().lower()
    algo = {32: "md5", 40: "sha1", 64: "sha256"}.get(len(h))
    if algo and all(c in "0123456789abcdef" for c in h):
        digest = hashlib.new(algo, given.encode("utf-8")).hexdigest()
        return secrets.compare_digest(h, digest)
    return False


def _user_payload(user: User) -> dict:
    return {
        "name": user.name,
        "role": user.role or "",
        "toleranceLevel": user.tolerance or "",
        "fName": user.fname or "",
        "pName": user.pname or "",
        "nName": user.nname or "",
        "displayName": user.display_name(),
        "mode": "db",
    }


def _find_user(login: str) -> User | None:
    with db.make_session() as session:
        return session.query(User).filter(User.name == login).first()


def _find_user_by_barcode(barcode: str) -> User | None:
    with db.make_session() as session:
        return session.query(User).filter(User.bar_code_data == barcode).first()


def authenticate_env(username: str, password: str, notice: str = "") -> dict:
    """Фолбэк: вход по паролю WEB_UI_PASSWORD (как _authenticate_env в RoketBot)."""
    expected = SETTINGS.web_ui_password
    if not expected:
        result = {
            "ok": False,
            "error": "БД недоступна, а WEB_UI_PASSWORD в .env не задан — вход невозможен",
        }
        if notice:
            result["notice"] = notice
        return result
    if secrets.compare_digest(expected.encode("utf-8"), password.encode("utf-8")):
        payload = {
            "name": username or "admin",
            "role": "локальный доступ",
            "toleranceLevel": "Фолбэк (без БД)",
            "fName": username or "admin",
            "pName": "",
            "nName": "",
            "displayName": username or "admin",
            "mode": "env",
        }
        if notice:
            payload["notice"] = notice
        return {"ok": True, "user": payload}
    return {"ok": False, "error": "Неверный пароль (режим локального доступа)"}


def authenticate(username: str, password: str) -> dict:
    """Общий вход: БД, при её недоступности — .env-фолбэк."""
    username = (username or "").strip()[:128]
    password = password or ""
    try:
        user = _find_user(username)
        if user is None:
            return {"ok": False, "error": "Пользователь не найден"}
        if not _verify_password(user.password or "", password):
            return {"ok": False, "error": "Неверный пароль"}
        return {"ok": True, "user": _user_payload(user)}
    except Exception as exc:  # noqa: BLE001 — любая ошибка БД означает фолбэк
        log.warning("Вход по БД не удался (%s) — пробуем WEB_UI_PASSWORD", exc)
        return authenticate_env(username, password, notice=str(exc))


def authenticate_barcode(barcode: str) -> dict:
    """Вход по штрихкоду пропуска (точное совпадение BarCodeData)."""
    barcode = (barcode or "").strip()[:128]
    try:
        user = _find_user_by_barcode(barcode)
        if user is None:
            return {"ok": False, "error": "Идентификатор (штрих-код) не найден в системе"}
        return {"ok": True, "user": _user_payload(user)}
    except Exception as exc:  # noqa: BLE001
        log.warning("Вход по штрихкоду недоступен (%s)", exc)
        return {"ok": False, "error": f"БД недоступна: {exc}"}


def create_session(user: dict) -> str:
    """Новый сессионный токен (в памяти процесса, как в RoketBot)."""
    _prune_sessions()
    token = secrets.token_urlsafe(32)
    _sessions[token] = {
        "username": user.get("name", ""),
        "role": user.get("role", ""),
        "mode": user.get("mode", "db"),
        "user": user,
        "expires": time.time() + session_ttl_seconds(),
    }
    return token


def get_session(token: str | None) -> dict | None:
    """Сессия по токену (копия dict) или None; истёкшие удаляются на лету."""
    if not token:
        return None
    session = _sessions.get(token)
    if session is None:
        return None
    if session["expires"] < time.time():
        _sessions.pop(token, None)
        return None
    return dict(session)


def drop_session(token: str | None) -> None:
    if token:
        _sessions.pop(token, None)


def _prune_sessions() -> None:
    now = time.time()
    expired = [t for t, s in _sessions.items() if s["expires"] < now]
    for t in expired:
        _sessions.pop(t, None)


def session_from_request(request: Request) -> dict | None:
    """Извлечь сессию из cookie запроса."""
    return get_session(request.cookies.get(SESSION_COOKIE))


def set_session_cookie(response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=session_ttl_seconds(),
        httponly=True,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")
