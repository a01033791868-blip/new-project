from datetime import datetime

from app.services.news_provider import NormalizedNews, assess_news_quality, canonicalize_url


def test_canonicalize_url_removes_tracking_params():
    raw = "https://www.example.com/a/b?utm_source=x&fbclid=y&id=10"
    cleaned = canonicalize_url(raw)
    assert cleaned == "https://example.com/a/b?id=10"


def test_assess_news_quality_accepts_matching_article():
    article = NormalizedNews(
        title="서울 아파트 입주 증가와 리빙 가구 수요 확대",
        source="test",
        url="https://news.example.com/item?utm_medium=a&id=1",
        summary="서울시 신규 입주 물량 증가로 인테리어와 가구 소비가 동반 확대되는 흐름이다.",
        published_at=datetime.utcnow(),
    )
    quality = assess_news_quality("서울", "real_estate", article)
    assert quality.is_allowed is True
    assert quality.quality_score >= 0.55
    assert quality.normalized_url.startswith("https://news.example.com")


def test_assess_news_quality_rejects_unrelated_article():
    article = NormalizedNews(
        title="해외 축구 리그 경기 결과",
        source="test",
        url="https://sports.example.com/1",
        summary="유럽 축구 경기 결과 요약",
        published_at=datetime.utcnow(),
    )
    quality = assess_news_quality("서울", "living", article)
    assert quality.is_allowed is False
    assert quality.filter_reason in {"region_mismatch", "topic_mismatch", "low_quality"}


def test_assess_news_quality_accepts_housing_development_topic():
    article = NormalizedNews(
        title="서울시 강남 주거단지 조성 및 재건축 추진으로 가구 수요 증가",
        source="test",
        url="https://news.example.com/housing-dev?id=22",
        summary="서울 지역 아파트 분양과 주거단지 조성 이슈가 확대되며 강남권 신규 가구 수요가 늘고 있다.",
        published_at=datetime.utcnow(),
    )
    quality = assess_news_quality("서울", "housing_development", article)
    assert quality.is_allowed is True
    assert quality.topic_match_score >= 0.2


def test_assess_news_quality_accepts_regional_economy_topic():
    article = NormalizedNews(
        title="서울 강남 상권 매출 회복과 고용 증가로 소비심리 개선",
        source="test",
        url="https://news.example.com/regional-economy?id=31",
        summary="서울 강남 주요 상권의 매출 증가와 고용 개선이 동시에 나타나며 지역경제 회복세가 이어지고 있다.",
        published_at=datetime.utcnow(),
    )
    quality = assess_news_quality("서울", "regional_economy", article)
    assert quality.is_allowed is True
    assert quality.topic_match_score >= 0.2
