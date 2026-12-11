"""Тесты документации в приложении (issue #22): список, поиск, статья, картинки."""

from __future__ import annotations


class TestDocsApi:
    def test_list(self, logged_client):
        resp = logged_client.get("/api/docs")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 6  # 6 статей-сидов из dasboard_ts + ассистент
        sections = {s["section"] for s in data["sections"]}
        assert "Статистика (DashBoard)" in sections
        assert "Ассистент и консоль" in sections

    def test_tree_structure(self, logged_client):
        data = logged_client.get("/api/docs").json()
        for section in data["sections"]:
            assert section["count"] == len(section["articles"])
            for art in section["articles"]:
                assert {"slug", "title", "section"} <= set(art)

    def test_search(self, logged_client):
        data = logged_client.get("/api/docs", params={"search": "монотонности"}).json()
        assert data["count"] == 1
        assert data["sections"][0]["articles"][0]["slug"] == "graph/overview"

    def test_search_by_content(self, logged_client):
        # «ТЧХ»: graph/overview (заголовок) + spec_editor/overview и
        # assistant/overview (в контенте)
        data = logged_client.get("/api/docs", params={"search": "ТЧХ"}).json()
        assert data["count"] == 3

    def test_search_empty(self, logged_client):
        data = logged_client.get("/api/docs", params={"search": "нет такой статьи"}).json()
        assert data["count"] == 0

    def test_article(self, logged_client):
        resp = logged_client.get("/api/docs/dashboard/overview")
        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "Обзор и работа со статистикой"
        assert "[[img:logo]]" in data["content"]  # маркер картинки в контенте
        assert data["imagesUsed"] == ["logo"]
        img = data["images"][0]
        assert img["placeholder"] == "logo"
        assert img["mimeType"] == "image/png"
        assert img["url"].startswith("/api/docs/image/")

    def test_article_not_found(self, logged_client):
        resp = logged_client.get("/api/docs/nonexistent-slug")
        assert resp.status_code == 404

    def test_image_bytes(self, logged_client):
        article = logged_client.get("/api/docs/dashboard/overview").json()
        img_url = article["images"][0]["url"]
        resp = logged_client.get(img_url)
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/png"
        assert resp.content[:8] == b"\x89PNG\r\n\x1a\n"  # PNG-магия BLOB'а
        assert len(resp.content) > 500

    def test_image_not_found(self, logged_client):
        resp = logged_client.get("/api/docs/image/99999")
        assert resp.status_code == 404
