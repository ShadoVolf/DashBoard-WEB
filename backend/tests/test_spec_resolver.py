"""Тесты порта spec_resolver.py (RoketBot → DashBoard-WEB)."""

from __future__ import annotations

from app.services import spec_resolver

NAMES = ["РК507-98.415М-220", "РК450-10М-144", "ГК-156-П-10М", "Etalon"]


def test_exact_with_cyrillic_and_comma():
    # сценарий из RoketBot: кириллица + запятая вместо точки
    res = spec_resolver.resolve_spec_name("рк507-98,415м-220", NAMES)
    assert res["spc"] == "РК507-98.415М-220"
    assert res["matched"] == "exact"


def test_exact_plain():
    res = spec_resolver.resolve_spec_name("Etalon", NAMES)
    assert res == {"spc": "Etalon", "matched": "exact", "query": "Etalon"}


def test_partial():
    res = spec_resolver.resolve_spec_name("РК450", NAMES)
    assert res["spc"] == "РК450-10М-144"
    assert res["matched"] == "partial"


def test_not_found():
    res = spec_resolver.resolve_spec_name("РК999", NAMES)
    assert res["spc"] is None
    assert "не найдена" in res["error"]


def test_ambiguous():
    res = spec_resolver.resolve_spec_name("ГК", ["ГК-156-П-10М", "ГК-156-П-20М"])
    assert res["spc"] is None
    assert res["candidates"]


def test_empty_query():
    assert spec_resolver.resolve_spec_name("", NAMES)["spc"] is None


def test_extract_spec_code():
    assert spec_resolver.extract_spec_code("партия по РК507-98.415М-220 готова") == "РК507-98.415М-220"
    assert spec_resolver.extract_spec_code("нет кода здесь") is None


def test_clean_translit():
    assert spec_resolver._clean("РК 507/98,415М") == "рк507-98-415м"
    assert spec_resolver._keys("рк507-98,415м-220") == {
        "рк507-98-415м-220",
        "pk507-98-415m-220",  # визуальная транслитерация Р→P, К→K (как в RoketBot)
    }
