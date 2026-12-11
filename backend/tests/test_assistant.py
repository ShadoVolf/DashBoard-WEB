"""Тесты ассистента (issue #21): навигация, chat_parser, LLM-фолбэк, ops-log, WS."""

from __future__ import annotations

import json

import pytest

from app.config import SETTINGS
from app.services import ai_parser, assistant_service, llm_client


@pytest.fixture(autouse=True)
def _clean_ops_log():
    assistant_service.clear_ops_log()
    yield
    assistant_service.clear_ops_log()


def _ask(client, text: str) -> dict:
    resp = client.post("/api/assistant/ask", json={"text": text})
    assert resp.status_code == 200, resp.text
    return resp.json()


# --- Навигация (прототип dasboard_ts) ---------------------------------------


class TestNavigation:
    def test_explicit_open(self, logged_client):
        data = _ask(logged_client, "открой статистику")
        assert data["source"] == "navigation"
        assert data["navigate"] == "dashboard"

    def test_explicit_graph(self, logged_client):
        data = _ask(logged_client, "перейди в графики резонаторов")
        assert data["navigate"] == "graph"

    def test_bare_keyword(self, logged_client):
        data = _ask(logged_client, "пары")
        assert data["navigate"] == "pairs"

    def test_summary(self, logged_client):
        data = _ask(logged_client, "сводка по базе")
        assert data["intent"] == "summary"
        assert "записей" in data["reply"] and "Годных" in data["reply"]

    def test_help(self, logged_client):
        data = _ask(logged_client, "помощь")
        assert "Команды ассистента" in data["reply"]


# --- Детерминированные команды (порт chat_parser.py) ------------------------


class TestChatParser:
    def test_spec_list(self, logged_client):
        data = _ask(logged_client, "список спецификаций")
        assert data["intent"] == "spec_list"
        assert "Etalon" in data["reply"]

    def test_spec_show(self, logged_client):
        data = _ask(logged_client, "спецификация Etalon")
        assert data["intent"] == "spec_show"
        assert "Нормы" in data["reply"]
        assert "Fr" in data["reply"]

    def test_interval_list(self, logged_client):
        data = _ask(logged_client, "список профилей")
        assert data["intent"] == "interval_list"
        assert "ПСИ -60..+85" in data["reply"]

    def test_intervals_by_spec(self, logged_client):
        data = _ask(logged_client, "интервалы РК-320-РТ-10М")
        assert data["intent"] == "intervals"
        assert "+60…+90" in data["reply"] or "60…90" in data["reply"]

    def test_stat_by_msk(self, logged_client):
        # 826-89 — одна партия Etalon на 20 резонаторов (сид seed_measurements)
        data = _ask(logged_client, "статистика мск 826-89")
        assert data["intent"] == "stat"
        assert "Etalon" in data["reply"]
        assert "Fr" in data["reply"] and "N=20" in data["reply"]

    def test_stat_by_msk_field(self, logged_client):
        data = _ask(logged_client, "статистика мск 826-89 по FL")
        assert data["intent"] == "stat"
        assert "FL" in data["reply"]

    def test_stat_unknown_msk(self, logged_client):
        data = _ask(logged_client, "статистика мск 999-999")
        assert data["intent"] == "stat"
        assert "нет записей" in data["reply"].lower() or "не найден" in data["reply"].lower()

    def test_stat_dead_end_falls_back_to_navigation(self, logged_client):
        """«статистика» без данных → навигация в модуль статистики."""
        data = _ask(logged_client, "статистика")
        assert data["navigate"] == "dashboard"

    def test_tchx(self, logged_client):
        data = _ask(logged_client, "тчх 826-88-001")
        assert data["intent"] == "tchx"
        assert "826-88-001" in data["reply"]
        assert "Mono" in data["reply"]

    def test_unknown_without_llm(self, logged_client, monkeypatch):
        monkeypatch.setattr(SETTINGS, "llm_enabled", False)
        data = _ask(logged_client, "мне нужны нормы на рк507-98,415м-220")
        assert data["source"] == "unknown"
        assert "не распознана" in data["reply"]


class TestProtocols:
    @pytest.fixture()
    def protocol_id(self, logged_client) -> int:
        resp = logged_client.post(
            "/api/protocols/create",
            json={"msk": "826-88*", "spc": "Etalon", "psiType": "ПСИ"},
        )
        assert resp.status_code == 200, resp.text
        return resp.json()["id"]

    def test_protocol_search(self, logged_client, protocol_id):
        data = _ask(logged_client, "протоколы мск 826-88")
        assert data["intent"] == "protocol_search"
        assert str(protocol_id) in data["reply"]

    def test_protocol_info(self, logged_client, protocol_id):
        data = _ask(logged_client, f"протокол ID {protocol_id}")
        assert data["intent"] == "protocol_info"
        assert f"ID {protocol_id}" in data["reply"]

    def test_protocol_pdf(self, logged_client, protocol_id):
        data = _ask(logged_client, f"протокол pdf ID {protocol_id}")
        assert data["intent"] == "protocol_pdf"
        assert data["protocolPdfUrl"] == f"/api/protocols/{protocol_id}/pdf"


# --- LLM-фолбэк (порт ai_parser.py) ------------------------------------------


class TestLlmFallback:
    def test_ai_parse_free_form(self, logged_client, monkeypatch):
        """Свободная формулировка → LLM возвращает JSON → интент stat."""
        monkeypatch.setattr(SETTINGS, "llm_enabled", True)

        def fake_chat(messages, **kwargs):
            assert "парсер команд" in messages[0]["content"]
            return json.dumps(
                {"intent": "stat", "params": {"msk": "826-88", "fields": ["Fr"]}},
                ensure_ascii=False,
            )

        monkeypatch.setattr(llm_client, "chat", fake_chat)
        # фраза без ключевых слов chat_parser — доходит до LLM-фолбэка
        data = _ask(logged_client, "какая годность у партии 826-88 в прошлом месяце")
        assert data["source"] == "llm"
        assert data["intent"] == "stat"
        assert "Etalon" in data["reply"] and "Fr" in data["reply"]

    def test_ai_parse_unit_coercion(self, monkeypatch):
        """_coerce_params: типы параметров, диапазоны номеров, даты."""
        payload = {
            "intent": "protocol_search",
            "params": {
                "msk": "826-88",
                "numbers": "ET-001-ET-003",
                "protokol_id": "12",
            },
        }
        out = ai_parser._coerce_params("protocol_search", payload["params"])
        assert out["numbers"] == ["ET-001", "ET-002", "ET-003"]
        assert out["protokol_id"] == 12

    def test_ai_parse_bad_json(self, monkeypatch):
        monkeypatch.setattr(llm_client, "chat", lambda *a, **k: "мусор без JSON")
        assert ai_parser.parse("что-нибудь") is None

    def test_ai_parse_llm_error(self, monkeypatch):
        def boom(*args, **kwargs):
            raise llm_client.LLMError("нет сервера")

        monkeypatch.setattr(llm_client, "chat", boom)
        assert ai_parser.parse("что-нибудь") is None


# --- Журнал операций (ConsoleDrawer) ------------------------------------------


class TestOpsLog:
    def test_user_in_ops_log(self, logged_client):
        _ask(logged_client, "открой архив")
        _ask(logged_client, "список спецификаций")
        resp = logged_client.get("/api/assistant/ops-log")
        assert resp.status_code == 200
        entries = resp.json()["log"]
        assert len(entries) >= 2
        assert all(e["user"] == "ivanov_av" for e in entries)  # логин в журнале
        assert entries[-1]["module"] == "Assistant"

    def test_error_logged(self, logged_client):
        _ask(logged_client, "статистика мск 999-999")
        resp = logged_client.get("/api/assistant/ops-log")
        levels = [e["level"] for e in resp.json()["log"]]
        assert "error" in levels  # ошибка выборки зафиксирована в журнале

    def test_clear(self, logged_client):
        _ask(logged_client, "пары")
        resp = logged_client.delete("/api/assistant/ops-log")
        assert resp.status_code == 200 and resp.json()["cleared"] >= 1
        assert logged_client.get("/api/assistant/ops-log").json()["count"] == 0


# --- WebSocket-канал -----------------------------------------------------------


class TestWebSocket:
    def test_ws_dialog(self, logged_client):
        with logged_client.websocket_connect("/api/assistant/ws") as ws:
            init = json.loads(ws.receive_text())
            assert init["type"] == "init"
            ws.send_text(json.dumps({"text": "сводка по базе"}, ensure_ascii=False))
            reply = json.loads(ws.receive_text())
            assert reply["type"] == "reply"
            assert "записей" in reply["payload"]["reply"]

    def test_ws_requires_session(self, client):
        # HTTP-middleware на WebSocket не действует — канал сам отклоняет без cookie
        with pytest.raises(Exception):  # noqa: B017 — close(1008) до accept
            with client.websocket_connect("/api/assistant/ws"):
                pass
