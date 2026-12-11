"""Тесты сервиса архива через API (issue #13)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_cascade_options(logged_client: TestClient):
    """Каскад: спецификации по типу, МСК/даты/файлы по спецификации."""
    resp = logged_client.get("/api/archive/cascade")
    assert resp.status_code == 200
    body = resp.json()
    assert body["sources"] == ["Основная", "Временная", "Архивная", "Все"]
    assert "Etalon" in body["specs"]
    assert "Etalon" in body["types"]  # NameR спецификации Etalon
    assert "826-88*" in body["msks"]

    resp = logged_client.get(
        "/api/archive/cascade", params={"rtype": "РК-409", "spc": "РК-409-20М-А"}
    )
    body = resp.json()
    assert body["specs"] == ["РК-409-20М-А"]
    assert body["msks"] == ["25-9014*"]

    resp = logged_client.get(
        "/api/archive/cascade", params={"rtype": "Etalon", "spc": "Etalon", "msk": "826-88*"}
    )
    body = resp.json()
    assert set(body["dates"]) == {"19.11.2026", "18.11.2026"}  # два замера МСК 826-88*


def test_search_by_msk_and_date(logged_client: TestClient):
    """Каскадная загрузка: МСК 826-88* + дата 19.11.2026 → 24 строки (замер 272909)."""
    resp = logged_client.get(
        "/api/archive/search",
        params={"spc": "Etalon", "msk": "826-88*", "date": "19.11.2026", "pageSize": 50},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 24
    assert body["pages"] == 1
    rows = body["rows"]
    assert {r["measureId"] for r in rows} == {272909}
    assert all(r["slotName"] == "ПСИ" for r in rows)
    assert all(r["status"] in ("Годен", "Брак") for r in rows)
    # Fr/F и статус присутствуют в каждой строке
    assert all("Fr" in r and "Mono" in r and "badParams" in r for r in rows)


def test_search_pagination(logged_client: TestClient):
    """Пагинация: 24 строки при pageSize=10 → страницы 10+10+4 без пересечений."""
    params = {"msk": "826-88*", "date": "19.11.2026", "pageSize": 10}
    p1 = logged_client.get("/api/archive/search", params={**params, "page": 1}).json()
    p2 = logged_client.get("/api/archive/search", params={**params, "page": 2}).json()
    p3 = logged_client.get("/api/archive/search", params={**params, "page": 3}).json()
    assert p1["total"] == 24 and p1["pages"] == 3
    assert len(p1["rows"]) == 10 and len(p2["rows"]) == 10 and len(p3["rows"]) == 4
    all_ids = [r["id"] for r in (*p1["rows"], *p2["rows"], *p3["rows"])]
    assert len(set(all_ids)) == 24


def test_search_by_numbers_range(logged_client: TestClient):
    """Поиск по диапазону номеров ET-001-ET-003 (партия CSV-debug-mask)."""
    resp = logged_client.get("/api/archive/search", params={"numbers": "ET-001-ET-003"})
    body = resp.json()
    assert body["total"] == 3
    assert [r["nRaw"] for r in body["rows"]] == ["ET-001", "ET-002", "ET-003"]
    assert all(r["msk"] == "CSV-debug-mask" for r in body["rows"])


def test_search_numbers_ignore_cascade(logged_client: TestClient):
    """Поиск по номерам игнорирует каскадные фильтры (как в DashBoard_New)."""
    resp = logged_client.get(
        "/api/archive/search", params={"spc": "ГК-156-П-10М", "msk": "26-6130*", "numbers": "ET-001"}
    )
    body = resp.json()
    assert body["total"] == 1
    assert body["rows"][0]["nRaw"] == "ET-001"


def test_search_number_substring(logged_client: TestClient):
    """Нераспознанный токен → поиск подстрокой по номеру."""
    resp = logged_client.get("/api/archive/search", params={"numbers": "001"})
    body = resp.json()
    assert body["total"] > 0
    assert all("001" in r["nRaw"] for r in body["rows"])


def test_search_status_filter(logged_client: TestClient):
    """Фильтр статуса: только Брак в партии 826-89* (или пусто, но не наоборот)."""
    resp = logged_client.get("/api/archive/search", params={"msk": "826-89*", "status": "Брак"})
    body = resp.json()
    assert all(r["status"] == "Брак" for r in body["rows"])
    resp = logged_client.get("/api/archive/search", params={"msk": "826-89*", "status": "Годен"})
    body = resp.json()
    assert all(r["status"] == "Годен" for r in body["rows"])


def test_source_filter(logged_client: TestClient):
    """Источник: Архивная → только замер 272604 (archive_flag в сидах)."""
    resp = logged_client.get("/api/archive/search", params={"source": "Архивная"})
    body = resp.json()
    assert body["total"] == 16
    assert {r["measureId"] for r in body["rows"]} == {272604}

    resp = logged_client.get("/api/archive/search", params={"source": "Временная"})
    body = resp.json()
    assert {r["measureId"] for r in body["rows"]} == {272510}


def test_temp_table(logged_client: TestClient):
    """Температурная таблица записи: 30 точек psidatatemp."""
    search = logged_client.get(
        "/api/archive/search", params={"msk": "826-88*", "date": "19.11.2026", "pageSize": 1}
    ).json()
    record_id = search["rows"][0]["id"]
    resp = logged_client.get("/api/archive/temp-table", params={"recordId": record_id})
    assert resp.status_code == 200
    body = resp.json()
    assert body["nRaw"] == search["rows"][0]["nRaw"]
    assert len(body["points"]) == 30
    temps = [p["temp"] for p in body["points"]]
    assert temps == sorted(temps) and temps[0] == -60 and temps[-1] == 85
    point = body["points"][0]
    assert set(point.keys()) == {"temp", "fPpm", "flPpm", "rOhm", "qK", "c0Pf", "rbOhm"}

    # по measureId + номеру
    resp = logged_client.get(
        "/api/archive/temp-table", params={"measureId": 272999, "number": "ET-002"}
    )
    assert resp.status_code == 200
    assert resp.json()["nRaw"] == "ET-002"

    resp = logged_client.get("/api/archive/temp-table", params={"recordId": 999999})
    assert resp.status_code == 404


def test_export_csv(logged_client: TestClient):
    """Экспорт CSV содержит выбранные строки (17 колонок, разделитель «;»)."""
    resp = logged_client.get(
        "/api/archive/export.csv",
        params={"spc": "Etalon", "msk": "826-88*", "date": "19.11.2026"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    text = resp.content.decode("utf-8-sig")
    lines = text.strip().splitlines()
    assert lines[0] == ";".join(
        ["ID", "Measure_ID", "Источник", "Спецификация", "МСК", "Дата", "Слот", "Номер",
         "Fr", "R", "C0", "C1", "L1", "Q", "Fptp", "Mono", "Статус"]
    )
    assert len(lines) == 25  # шапка + 24 строки
    data_row = lines[1].split(";")
    assert data_row[7] == "826-88-001"  # Номер
    assert data_row[3] == "Etalon"


def test_delete_restore_and_log(logged_client: TestClient):
    """Удаление с журналом → восстановление из снимка → журнал действий."""
    rows = logged_client.get(
        "/api/archive/search", params={"msk": "826-89*", "pageSize": 3}
    ).json()["rows"]
    ids = [r["id"] for r in rows]
    numbers = sorted(r["nRaw"] for r in rows)

    resp = logged_client.post("/api/archive/delete", json={"ids": ids})
    assert resp.status_code == 200
    body = resp.json()
    assert body["deleted"] == 3

    # строки исчезли из архива
    after = logged_client.get("/api/archive/search", params={"msk": "826-89*"}).json()
    assert after["total"] == 20 - 3
    assert {r["id"] for r in after["rows"]}.isdisjoint(set(ids))

    # журнал действий зафиксировал удаление
    log = logged_client.get("/api/archive/actions-log").json()["entries"]
    assert log[0]["action"] == "delete"
    assert log[0]["rowsMain"] == 3
    assert log[0]["operator"] == "ivanov_av"

    # журнал удалений (снимки) и восстановление одной записи
    deleted = logged_client.get("/api/archive/deleted-log").json()["entries"]
    assert len(deleted) == 3
    assert {e["n"] for e in deleted} == set(numbers)
    target = next(e for e in deleted if e["n"] == numbers[0])
    resp = logged_client.post("/api/archive/restore", json={"logId": target["id"]})
    assert resp.status_code == 200
    assert resp.json()["n"] == numbers[0]

    restored = logged_client.get("/api/archive/search", params={"msk": "826-89*"}).json()
    assert restored["total"] == 20 - 2
    assert numbers[0] in {r["nRaw"] for r in restored["rows"]}

    # повторное восстановление невозможно
    resp = logged_client.post("/api/archive/restore", json={"logId": target["id"]})
    assert resp.status_code == 400


def test_delete_requires_ids(logged_client: TestClient):
    resp = logged_client.post("/api/archive/delete", json={"ids": []})
    assert resp.status_code == 400


def test_parse_numbers_range_limit():
    """Порт parse_numbers_input: разворот диапазона с шириной числа."""
    from app.services.archive_service import parse_numbers_input

    assert parse_numbers_input("JN4450") == ["JN4450"]
    assert parse_numbers_input("JN4450,JN4451") == ["JN4450", "JN4451"]
    assert parse_numbers_input("JN4450-JN4452") == ["JN4450", "JN4451", "JN4452"]
    assert parse_numbers_input("JN4450-4452") == ["JN4450", "JN4451", "JN4452"]
    assert parse_numbers_input("ET-001-ET-003") == ["ET-001", "ET-002", "ET-003"]
    # номера с дефисами внутри — одиночные (не диапазоны)
    assert parse_numbers_input("26-6130-001") == ["26-6130-001"]
    assert parse_numbers_input("26-6130-001 26-6130-002") == ["26-6130-001", "26-6130-002"]
    # диапазон с дефисами: полная и короткая формы
    assert parse_numbers_input("26-6130-001-26-6130-003") == [
        "26-6130-001", "26-6130-002", "26-6130-003"
    ]
    assert parse_numbers_input("26-6130-001-003") == [
        "26-6130-001", "26-6130-002", "26-6130-003"
    ]
    assert parse_numbers_input("  ") is None
    assert parse_numbers_input("!!!") == ["!!!"]
