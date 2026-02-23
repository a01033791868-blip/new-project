from datetime import datetime

import httpx

from app.core.config import settings
from app.services.news_provider import fetch_news


class _FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def test_fetch_news_google_cse_returns_normalized_items(monkeypatch):
    monkeypatch.setattr(settings, "news_provider", "google_cse")
    monkeypatch.setattr(settings, "google_api_key", "test-key")
    monkeypatch.setattr(settings, "google_cse_id", "test-cse")

    class _FakeClient:
        def __init__(self, *args, **kwargs):  # noqa: ANN002, ANN003
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):  # noqa: ANN001
            return False

        def get(self, _url, params=None):
            if params and params.get("start") == 1:
                return _FakeResponse(
                    200,
                    {
                        "items": [
                            {
                                "title": "서울 강남 상권 매출 증가",
                                "link": "https://example.com/news/1",
                                "snippet": "서울 지역 소비가 회복되고 있다.",
                                "displayLink": "example.com",
                                "pagemap": {
                                    "metatags": [
                                        {"article:published_time": "2026-02-20T09:00:00+09:00"}
                                    ]
                                },
                            },
                            {
                                "title": "링크 없는 데이터",
                                "snippet": "skip me",
                            },
                        ]
                    },
                )
            return _FakeResponse(200, {"items": []})

    monkeypatch.setattr(httpx, "Client", _FakeClient)

    items = fetch_news(
        "서울",
        "regional_economy",
        datetime(2026, 2, 1),
        datetime(2026, 2, 23, 23, 59, 59),
    )
    assert len(items) == 1
    assert items[0].title == "서울 강남 상권 매출 증가"
    assert items[0].url == "https://example.com/news/1"
    assert items[0].source == "example.com"
    assert "소비가 회복" in items[0].summary


def test_fetch_news_google_cse_missing_credentials_returns_empty(monkeypatch):
    monkeypatch.setattr(settings, "news_provider", "google_cse")
    monkeypatch.setattr(settings, "google_api_key", "")
    monkeypatch.setattr(settings, "google_cse_id", "")

    items = fetch_news(
        "서울",
        "real_estate",
        datetime(2026, 2, 1),
        datetime(2026, 2, 23, 23, 59, 59),
    )
    assert items == []


def test_fetch_news_google_cse_non_200_returns_empty(monkeypatch):
    monkeypatch.setattr(settings, "news_provider", "google_cse")
    monkeypatch.setattr(settings, "google_api_key", "test-key")
    monkeypatch.setattr(settings, "google_cse_id", "test-cse")

    class _FakeClient:
        def __init__(self, *args, **kwargs):  # noqa: ANN002, ANN003
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):  # noqa: ANN001
            return False

        def get(self, _url, params=None):  # noqa: ARG002
            return _FakeResponse(403, {"error": {"message": "quota exceeded"}})

    monkeypatch.setattr(httpx, "Client", _FakeClient)

    items = fetch_news(
        "서울",
        "living",
        datetime(2026, 2, 1),
        datetime(2026, 2, 23, 23, 59, 59),
    )
    assert items == []
