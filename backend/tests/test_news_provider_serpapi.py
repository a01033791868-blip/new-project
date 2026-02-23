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


def test_fetch_news_serpapi_returns_items(monkeypatch):
    monkeypatch.setattr(settings, "news_provider", "serpapi")
    monkeypatch.setattr(settings, "serpapi_key", "test-serp-key")

    class _FakeClient:
        def __init__(self, *args, **kwargs):  # noqa: ANN002, ANN003
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):  # noqa: ANN001
            return False

        def get(self, _url, params=None):  # noqa: ARG002
            return _FakeResponse(
                200,
                {
                    "news_results": [
                        {
                            "title": "서울 강남 가구 상권 매출 반등",
                            "link": "https://example.com/a",
                            "snippet": "가구와 리빙 소비가 증가했다.",
                            "source": "Example News",
                            "date": "2026-02-20T10:00:00+09:00",
                        }
                    ]
                },
            )

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    rows = fetch_news("서울", "living", datetime(2026, 2, 1), datetime(2026, 2, 23, 23, 59, 59))
    assert len(rows) == 1
    assert rows[0].title.startswith("서울 강남")
    assert rows[0].url == "https://example.com/a"
    assert rows[0].source == "Example News"


def test_fetch_news_serpapi_missing_key_returns_empty(monkeypatch):
    monkeypatch.setattr(settings, "news_provider", "serpapi")
    monkeypatch.setattr(settings, "serpapi_key", "")
    rows = fetch_news("서울", "living", datetime(2026, 2, 1), datetime(2026, 2, 23, 23, 59, 59))
    assert rows == []


def test_fetch_news_serpapi_error_returns_empty(monkeypatch):
    monkeypatch.setattr(settings, "news_provider", "serpapi")
    monkeypatch.setattr(settings, "serpapi_key", "test-serp-key")

    class _FakeClient:
        def __init__(self, *args, **kwargs):  # noqa: ANN002, ANN003
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):  # noqa: ANN001
            return False

        def get(self, _url, params=None):  # noqa: ARG002
            return _FakeResponse(200, {"error": "Invalid API key"})

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    rows = fetch_news("서울", "living", datetime(2026, 2, 1), datetime(2026, 2, 23, 23, 59, 59))
    assert rows == []
