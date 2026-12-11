"""Мост к LLM для AI-разбора команд (OpenAI-совместимый API / LM Studio).

Порт RoketBot/llm_client.py (источник — Statistik/LLM.py из DashBoard_New):
тот же транспорт (/v1/chat/completions, /v1/models), упрощённый до задач
ассистента:
  * без tool calling — ассистент возвращает строгий JSON {"intent": ..., "params": ...}
    (разбор выполняет ai_parser.py);
  * HTTP-клиент — httpx вместо requests (как во всём DashBoard-WEB);
  * LLM недоступен → LLMError, детерминированные команды работают без него.
"""

from __future__ import annotations

import logging
import re

import httpx

from ..config import SETTINGS

log = logging.getLogger("dashboard.llm")

_TIMEOUT_CONNECT = 10.0


class LLMError(RuntimeError):
    """Ошибка обращения к LLM-серверу."""


def _headers() -> dict:
    h = {"Content-Type": "application/json"}
    if SETTINGS.llm_api_key:
        h["Authorization"] = f"Bearer {SETTINGS.llm_api_key}"
    return h


def _chat_url() -> str:
    return SETTINGS.llm_base_url.rstrip("/") + "/v1/chat/completions"


def _models_url() -> str:
    return SETTINGS.llm_base_url.rstrip("/") + "/v1/models"


def check_available(timeout: float = 5.0) -> tuple[bool, str]:
    """Доступность сервера и модели: (ok, описание)."""
    try:
        r = httpx.get(_models_url(), headers=_headers(), timeout=timeout)
    except Exception as e:  # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"
    if r.status_code != 200:
        return False, f"HTTP {r.status_code}"
    try:
        data = r.json()
    except ValueError:
        return False, "ответ не JSON"
    ids = [m.get("id") for m in data.get("data") or []]
    if SETTINGS.llm_model and ids and SETTINGS.llm_model not in ids:
        return False, (
            f"модель {SETTINGS.llm_model!r} не загружена (доступны: {', '.join(map(str, ids[:5]))})"
        )
    return True, f"модель {SETTINGS.llm_model or '(default)'} готова"


def chat(
    messages: list[dict],
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    """POST /v1/chat/completions → текст первого ответа.

    При 400 с упоминанием response_format/ролей повторяет запрос без model —
    упрощённый аналог _chat() из Statistik/LLM.py.
    """
    payload: dict = {
        "model": SETTINGS.llm_model or None,
        "messages": messages,
        "temperature": SETTINGS.llm_temperature if temperature is None else temperature,
        "max_tokens": SETTINGS.llm_max_tokens if max_tokens is None else max_tokens,
        "stream": False,
    }
    if not payload["model"]:
        payload.pop("model")
    for attempt in (1, 2):
        try:
            r = httpx.post(
                _chat_url(),
                headers=_headers(),
                json=payload,
                timeout=(_TIMEOUT_CONNECT, SETTINGS.llm_timeout),
            )
        except Exception as e:  # noqa: BLE001
            raise LLMError(f"{type(e).__name__}: {e}") from e
        if r.status_code == 400 and attempt == 1:
            log.warning("LLM HTTP 400, повтор без model: %s", (r.text or "")[:300])
            payload.pop("model", None)
            continue
        if r.status_code != 200:
            raise LLMError(f"HTTP {r.status_code}: {(r.text or '')[:300]}")
        try:
            data = r.json()
        except ValueError as e:
            raise LLMError("ответ не JSON") from e
        try:
            content = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError) as e:
            raise LLMError("пустой ответ модели") from e
        return _clean(content)
    raise LLMError("HTTP 400 после повтора")


def _clean(text: str) -> str:
    """Убрать служебные теги reasoning-моделей (порт _clean)."""
    text = re.sub(r"</?think>", "", text or "")
    text = re.sub(r"<\|[^|]*\|>", "", text)
    return text.strip()
