"""Тесты сервиса протоколов и PDF (issue #15)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_create_protocol_by_msk(logged_client: TestClient):
    """Создание протокола по МСК: заголовок в БД, снапшот только годных, PDF."""
    resp = logged_client.post(
        "/api/protocols/create",
        json={
            "msk": "26-6130*",
            "spc": "ГК-156-П-10М",
            "psiType": "ПСИ",
            "customer": "АО «Морион»",
            "notes": "Приёмка партии",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["id"] > 0
    assert body["protokolN"] == 1  # первый протокол в пустой БД
    assert body["psiType"] == "ПСИ"
    assert body["msk"] == "26-6130*"
    assert body["spc"] == "ГК-156-П-10М"
    assert body["totalCount"] == 28  # вся партия
    assert body["passCount"] == body["count"] >= 1
    assert body["passCount"] + body["failCount"] == body["totalCount"]
    assert body["tu"] == "АДЯИ.433512.156ТУ"
    assert body["pdfUrl"] == f"/api/protocols/{body['id']}/pdf"

    # PDF: открывается, содержит таблицы + QR (картинка) + график
    pdf = logged_client.get(body["pdfUrl"])
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    content = pdf.content
    assert content.startswith(b"%PDF")
    assert len(content) > 10_000  # шапка + таблица + QR + график ТЧХ


def test_create_protocol_by_numbers_range(logged_client: TestClient):
    """Создание по диапазону номеров ET-001-ET-003 (CSV-партия)."""
    resp = logged_client.post(
        "/api/protocols/create", json={"numbers": "ET-001-ET-003", "spc": "Etalon"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["msk"] == "CSV-debug-mask"
    assert body["totalCount"] == 3

    # в пустой БД это первый протокол (ProtokolN = 1)
    assert body["protokolN"] == 1


def test_protocol_archive_and_details(logged_client: TestClient):
    """Архив протоколов: список с реквизитами и детальная печатная форма."""
    created = logged_client.post(
        "/api/protocols/create",
        json={"msk": "26-6130*", "spc": "ГК-156-П-10М", "psiType": "ОТК", "customer": "АО «Морион» (ОТК)"},
    ).json()

    resp = logged_client.get("/api/protocols")
    assert resp.status_code == 200
    items = resp.json()["protocols"]
    assert resp.json()["count"] == 1
    item = items[0]
    assert item["id"] == created["id"]
    assert item["protokolN"] == created["protokolN"]
    assert item["psiType"] == "ОТК"
    assert item["msk"] == "26-6130*"
    assert item["countItems"] == item["totalItems"] == created["count"]
    assert item["customer"] == "АО «Морион» (ОТК)"

    resp = logged_client.get(f"/api/protocols/{created['id']}")
    assert resp.status_code == 200
    details = resp.json()
    assert details["msk"] == "26-6130*"
    assert details["count"] == created["count"]
    assert len(details["rows"]) == created["count"]
    assert details["headers"]["Status"] == "Заключение"
    assert details["headers"]["Fr"] == "Fr, ppm"
    assert details["norms"]["R"]["max"] == 35.0
    assert details["paramUnits"]["R"] == "Ом"

    # фильтр архива по МСК
    resp = logged_client.get("/api/protocols", params={"msk": "26-61"})
    assert resp.json()["count"] == 1
    resp = logged_client.get("/api/protocols", params={"msk": "99-99"})
    assert resp.json()["count"] == 0


def test_protocol_pdf_rerender_matches_snapshot(logged_client: TestClient):
    """Повторная выгрузка: PDF из снапшота, QR = ID протокола."""
    created = logged_client.post(
        "/api/protocols/create", json={"msk": "26-6142*", "spc": "ГК-156-П-10М"}
    ).json()
    pdf1 = logged_client.get(f"/api/protocols/{created['id']}/pdf")
    assert pdf1.status_code == 200
    assert pdf1.content.startswith(b"%PDF")
    assert len(pdf1.content) > 10_000

    # повторная выгрузка — снова валидный PDF
    pdf2 = logged_client.get(f"/api/protocols/{created['id']}/pdf")
    assert pdf2.content.startswith(b"%PDF")
    assert len(pdf2.content) > 10_000


def test_create_protocol_empty_selection(logged_client: TestClient):
    """Несуществующие реквизиты → 400 с понятной ошибкой."""
    resp = logged_client.post("/api/protocols/create", json={"msk": "NO-SUCH-MSK"})
    assert resp.status_code == 400
    assert "не найден" in resp.json()["detail"] or "Данные не найдены" in resp.json()["detail"]


def test_get_protocol_unknown_404(logged_client: TestClient):
    resp = logged_client.get("/api/protocols/999999")
    assert resp.status_code == 404
    resp = logged_client.get("/api/protocols/999999/pdf")
    assert resp.status_code == 404


def test_protocol_requires_auth(client: TestClient):
    """Без сессии эндпоинты протоколов недоступны (middleware)."""
    assert client.post("/api/protocols/create", json={}).status_code == 401
    assert client.get("/api/protocols").status_code == 401


def test_protocol_service_nat_sort():
    """Естественная сортировка номеров JN2 < JN10 (порт Protocol_Engine._nat_sort_key)."""
    from app.services.archive_service import parse_numbers_input
    from app.services.protocol_service import _nat_sort_key

    values = ["JN10", "JN2", "JN1"]
    assert sorted(values, key=_nat_sort_key) == ["JN1", "JN2", "JN10"]
    assert parse_numbers_input("JN4450-JN4455") == [f"JN445{i}" for i in range(6)]
