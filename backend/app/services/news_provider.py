from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import html
import logging
import re
from typing import Any
from urllib.parse import parse_qsl, quote_plus, urlencode, urlsplit, urlunsplit
import xml.etree.ElementTree as ET

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

TAG_RE = re.compile(r"<[^>]+>")
WHITESPACE_RE = re.compile(r"\s+")
TRACKING_QUERY_KEYS = {
    "fbclid",
    "gclid",
    "igshid",
    "mc_cid",
    "mc_eid",
}

REGION_ALIASES = {
    "서울": ["서울", "서울시", "강남", "강북", "송파", "마포"],
    "인천": ["인천", "인천시", "송도", "부평"],
    "경기": ["경기", "경기도", "수원", "성남", "용인", "고양"],
    "대전": ["대전", "대전시", "유성", "서구"],
    "대구": ["대구", "대구시", "수성", "달서"],
    "부산": ["부산", "부산시", "해운대", "서면"],
    "울산": ["울산", "울산시", "남구", "북구", "동구", "중구", "울주"],
    "광주": ["광주", "광주시", "상무", "첨단"],
}

# 가구·리빙·부동산·주거단지 + 지역 경제 상황 (넓은 키워드로 기사 수 확대)
TOPIC_KEYWORDS = {
    "living": [
        "리빙", "인테리어", "가구", "홈오피스", "수납", "생활용품", "가구 매장", "가구 판매",
        "가전", "침대", "소파", "책상", "의자", "수납장", "인테리어 시공", "이사",
    ],
    "real_estate": [
        "부동산", "주거", "아파트", "분양", "재개발", "입주", "매매", "전세", "월세",
        "부동산 개발", "주거단지", "집값", "실거래", "건축", "주택", "오피스텔",
    ],
    "housing_development": [
        "부동산 개발", "주거단지 조성", "주거단지", "택지 개발", "아파트 분양", "입주",
        "신축", "재건축", "도시개발", "택지", "분양가", "입주물량",
    ],
    # 지역 경제 상황: 상권·소비·고용·매출·성장 등
    "regional_economy": [
        "경제", "지역경제", "상권", "소비", "소득", "고용", "매출", "성장", "경기",
        "소비지출", "소비트렌드", "소비동향", "재정", "투자", "창업", "영업",
        "매장", "쇼핑", "유통", "소매", "도소매", "지역발전", "지역투자",
        "실업", "취업", "일자리", "임금", "소득증가", "지출", "소비심리",
    ],
}


@dataclass
class NormalizedNews:
    title: str
    source: str
    url: str
    summary: str
    published_at: datetime


@dataclass
class NewsQualityResult:
    normalized_url: str
    title_hash: str
    quality_score: float
    region_match_score: float
    topic_match_score: float
    is_allowed: bool
    filter_reason: str | None = None


def _clean_text(value: str) -> str:
    text = TAG_RE.sub("", html.unescape(value or ""))
    return WHITESPACE_RE.sub(" ", text).strip()


def canonicalize_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    if not parts.scheme or not parts.netloc:
        return raw

    keep_pairs = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        lowered = key.lower()
        if lowered.startswith("utm_") or lowered in TRACKING_QUERY_KEYS:
            continue
        keep_pairs.append((key, value))
    keep_pairs.sort()

    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]

    query = urlencode(keep_pairs, doseq=True)
    path = parts.path or "/"
    return urlunsplit((parts.scheme.lower(), netloc, path, query, ""))


def _region_score(region_name: str, text: str) -> float:
    candidates = REGION_ALIASES.get(region_name, [region_name])
    hits = sum(1 for keyword in candidates if keyword and keyword in text)
    if hits == 0:
        return 0.0
    return min(1.0, hits / max(1, len(candidates)) * 1.4)


def _topic_score(topic: str, text: str) -> float:
    keywords = TOPIC_KEYWORDS.get(topic, [topic])
    hits = sum(1 for keyword in keywords if keyword and keyword in text)
    if hits == 0:
        return 0.0
    return min(1.0, hits / max(1, len(keywords)) * 2.0)


def _get_exclude_patterns() -> list[str]:
    return [p.strip().lower() for p in settings.news_exclude_patterns.split(",") if p.strip()]


def assess_news_quality(region_name: str, topic: str, article: NormalizedNews) -> NewsQualityResult:
    normalized_url = canonicalize_url(article.url)
    title_hash = hashlib.sha256(_clean_text(article.title).lower().encode()).hexdigest()

    haystack = f"{article.title} {article.summary}".lower()
    region_score = _region_score(region_name, haystack)
    topic_score = _topic_score(topic, haystack)
    length_bonus = 0.1 if len(_clean_text(article.summary)) >= 40 else 0.0
    quality_score = min(1.0, 0.2 + region_score * 0.45 + topic_score * 0.35 + length_bonus)

    if not normalized_url:
        return NewsQualityResult(
            normalized_url=article.url,
            title_hash=title_hash,
            quality_score=quality_score,
            region_match_score=region_score,
            topic_match_score=topic_score,
            is_allowed=False,
            filter_reason="missing_url",
        )
    if region_score < settings.news_region_match_min_score:
        return NewsQualityResult(
            normalized_url=normalized_url,
            title_hash=title_hash,
            quality_score=quality_score,
            region_match_score=region_score,
            topic_match_score=topic_score,
            is_allowed=False,
            filter_reason="region_mismatch",
        )
    if topic_score < settings.news_topic_match_min_score:
        return NewsQualityResult(
            normalized_url=normalized_url,
            title_hash=title_hash,
            quality_score=quality_score,
            region_match_score=region_score,
            topic_match_score=topic_score,
            is_allowed=False,
            filter_reason="topic_mismatch",
        )

    for pattern in _get_exclude_patterns():
        if pattern in haystack:
            return NewsQualityResult(
                normalized_url=normalized_url,
                title_hash=title_hash,
                quality_score=quality_score,
                region_match_score=region_score,
                topic_match_score=topic_score,
                is_allowed=False,
                filter_reason=f"excluded_pattern:{pattern}",
            )

    if quality_score < settings.news_min_quality_score:
        return NewsQualityResult(
            normalized_url=normalized_url,
            title_hash=title_hash,
            quality_score=quality_score,
            region_match_score=region_score,
            topic_match_score=topic_score,
            is_allowed=False,
            filter_reason="low_quality",
        )

    return NewsQualityResult(
        normalized_url=normalized_url,
        title_hash=title_hash,
        quality_score=quality_score,
        region_match_score=region_score,
        topic_match_score=topic_score,
        is_allowed=True,
        filter_reason=None,
    )


def _parse_naver_date(value: str) -> datetime:
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo:
            return dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except Exception:  # noqa: BLE001
        return datetime.utcnow()


def _topic_query_map_ko() -> dict[str, str]:
    return {
        "living": "가구 OR 리빙 OR 인테리어 OR 가구매장 OR 가구판매 OR 홈오피스 OR 수납 OR 이사",
        "real_estate": "부동산 OR 아파트 OR 전세 OR 이사 OR 분양 OR 입주 OR 재개발 OR 집값 OR 주택",
        "housing_development": "부동산개발 OR 주거단지조성 OR 주거단지 OR 택지개발 OR 아파트분양 OR 입주 OR 신축 OR 재건축",
        "regional_economy": "경제 OR 상권 OR 소비 OR 고용 OR 매출 OR 경기 OR 소비동향 OR 창업 OR 영업 OR 지역발전 OR 일자리",
    }


def _topic_query_variants_ko(region_name: str, topic: str) -> list[str]:
    base = _topic_query_map_ko()
    default_query = f"{region_name} ({base.get(topic, topic)})"
    variants: dict[str, list[str]] = {
        "living": [
            f'{region_name} (가구 OR 리빙 OR 인테리어 OR 홈오피스 OR 수납)',
            f'{region_name} (가구 매장 OR 가구 판매 OR 인테리어 시공)',
        ],
        "real_estate": [
            f'{region_name} (부동산 OR 아파트 OR 분양 OR 입주 OR 전세)',
            f'{region_name} (주택 OR 오피스텔 OR 집값 OR 실거래)',
        ],
        "housing_development": [
            f'{region_name} ("주거단지 조성" OR "택지 개발" OR 재건축 OR 신축)',
            f'{region_name} ("부동산 개발" OR "아파트 분양" OR "도시개발")',
            f"{region_name} (정비사업 OR 재개발 OR 재건축 OR 입주물량 OR 택지지구 OR 도시정비)",
        ],
        "regional_economy": [
            f'{region_name} ("지역경제" OR 상권 OR 고용 OR 일자리 OR 소비동향)',
            f'{region_name} (매출 OR 소비 OR 경기 OR 창업 OR 지역발전)',
            f"{region_name} (자영업 OR 소상공인 OR 상업시설 OR 유통 OR 소비심리)",
        ],
    }
    return variants.get(topic, [default_query])


def _topic_hint_text(topic: str) -> str:
    keywords = TOPIC_KEYWORDS.get(topic, [])
    if not keywords:
        return ""
    return " ".join(keywords[:8])


def _parse_datetime_flexible(value: str) -> datetime | None:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001
        try:
            dt = parsedate_to_datetime(raw)
        except Exception:  # noqa: BLE001
            return None
    if dt.tzinfo:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _extract_google_cse_published_at(item: dict[str, Any]) -> datetime:
    pagemap = item.get("pagemap") or {}
    metatags = pagemap.get("metatags") or []
    meta = metatags[0] if isinstance(metatags, list) and metatags else {}

    candidate_keys = [
        "article:published_time",
        "og:published_time",
        "article:modified_time",
        "pubdate",
        "publishdate",
        "date",
        "dc.date",
        "parsely-pub-date",
    ]
    for key in candidate_keys:
        parsed = _parse_datetime_flexible((meta or {}).get(key, ""))
        if parsed is not None:
            return parsed

    return datetime.utcnow()


def fetch_news(
    region_name: str,
    topic: str,
    from_date: datetime,
    to_date: datetime,
) -> list[NormalizedNews]:
    provider = settings.news_provider.lower()
    if provider == "serpapi":
        rows = _fetch_from_serpapi(region_name, topic, from_date, to_date)
        if rows:
            return rows
        logger.warning("serpapi returned no rows, fallback to google_rss: region=%s topic=%s", region_name, topic)
        rows = _fetch_from_google_rss(region_name, topic, from_date, to_date)
        if rows:
            return rows
        return _fetch_from_naver(region_name, topic, from_date, to_date)
    if provider == "google_cse":
        return _fetch_from_google_cse(region_name, topic, from_date, to_date)
    if provider == "google_rss":
        return _fetch_from_google_rss(region_name, topic, from_date, to_date)
    if provider == "naver":
        return _fetch_from_naver(region_name, topic, from_date, to_date)
    if provider == "newsapi":
        return _fetch_from_newsapi(region_name, topic, from_date, to_date)
    logger.warning("unknown news provider '%s', fallback to google_rss", provider)
    return _fetch_from_google_rss(region_name, topic, from_date, to_date)


def _fetch_from_serpapi(
    region_name: str,
    topic: str,
    from_date: datetime,
    to_date: datetime,
) -> list[NormalizedNews]:
    if not settings.serpapi_key:
        logger.warning("serpapi key is missing")
        return []

    rows: list[dict[str, Any]] = []
    query_variants = _topic_query_variants_ko(region_name, topic)

    try:
        with httpx.Client(timeout=20.0) as client:
            for query in query_variants:
                params = {
                    "api_key": settings.serpapi_key,
                    "engine": "google",
                    "tbm": "nws",
                    "q": query,
                    "hl": "ko",
                    "gl": "kr",
                    "num": 20,
                    "tbs": f"cdr:1,cd_min:{from_date.strftime('%m/%d/%Y')},cd_max:{to_date.strftime('%m/%d/%Y')}",
                }
                response = client.get("https://serpapi.com/search.json", params=params)
                if response.status_code != 200:
                    logger.warning("serpapi non-200 response: %s", response.status_code)
                    continue
                payload = response.json()
                if payload.get("error"):
                    logger.warning("serpapi error response: %s", payload.get("error"))
                    continue
                rows.extend(payload.get("news_results", []) or [])
    except Exception as exc:  # noqa: BLE001
        logger.warning("serpapi request failed: %s", exc)
        return []

    if not rows:
        return []

    result: list[NormalizedNews] = []
    seen_urls: set[str] = set()
    for row in rows:
        title = _clean_text(row.get("title", ""))
        url = (row.get("link", "") or "").strip()
        if not title or not url:
            continue
        normalized_url = canonicalize_url(url)
        if normalized_url in seen_urls:
            continue
        seen_urls.add(normalized_url)

        snippet = _clean_text(row.get("snippet", ""))
        topic_hint = _topic_hint_text(topic)
        enriched_summary = _clean_text(f"{snippet} {region_name} {topic_hint}")
        source = _clean_text(row.get("source", "")) or "serpapi"

        # SerpAPI news date는 상대시간/문자열이 많아 파싱 실패 시 현재시각으로 fallback
        published_at = _parse_datetime_flexible(row.get("date", "")) or datetime.utcnow()
        if published_at < from_date or published_at > to_date:
            continue

        result.append(
            NormalizedNews(
                title=title,
                source=source,
                url=url,
                summary=enriched_summary or f"{region_name} {topic} 관련 뉴스",
                published_at=published_at,
            )
        )
        if len(result) >= 30:
            break
    return result


def _fetch_from_google_cse(
    region_name: str,
    topic: str,
    from_date: datetime,
    to_date: datetime,
) -> list[NormalizedNews]:
    if not settings.google_api_key or not settings.google_cse_id:
        logger.warning("google_cse credentials are missing")
        return []

    topic_map = _topic_query_map_ko()
    query = f"{region_name} ({topic_map.get(topic, topic)})"
    date_sort = f"date:r:{from_date.strftime('%Y%m%d')}:{to_date.strftime('%Y%m%d')}"
    max_items = 20
    result: list[NormalizedNews] = []

    with httpx.Client(timeout=15.0) as client:
        for start in (1, 11):
            params = {
                "key": settings.google_api_key,
                "cx": settings.google_cse_id,
                "q": query,
                "num": 10,
                "start": start,
                "lr": "lang_ko",
                "gl": "kr",
                "safe": "off",
                "sort": date_sort,
            }
            try:
                response = client.get("https://www.googleapis.com/customsearch/v1", params=params)
            except Exception as exc:  # noqa: BLE001
                logger.warning("google_cse request failed: %s", exc)
                return []

            if response.status_code != 200:
                logger.warning("google_cse non-200 response: %s", response.status_code)
                return []

            items = response.json().get("items", [])
            if not items:
                break

            for item in items:
                title = _clean_text(item.get("title", ""))
                url = (item.get("link", "") or "").strip()
                summary = _clean_text(item.get("snippet", ""))
                if not title or not url:
                    continue

                published_at = _extract_google_cse_published_at(item)
                if published_at < from_date or published_at > to_date:
                    continue

                source = _clean_text(item.get("displayLink", "")) or "google_cse"
                result.append(
                    NormalizedNews(
                        title=title,
                        source=source,
                        url=url,
                        summary=summary or f"{region_name} {topic} 관련 뉴스",
                        published_at=published_at,
                    )
                )
                if len(result) >= max_items:
                    return result

    return result


def _fetch_from_google_rss(
    region_name: str,
    topic: str,
    from_date: datetime,
    to_date: datetime,
) -> list[NormalizedNews]:
    # 가구·리빙·부동산·지역 경제 (넓은 키워드로 기사 수 확대)
    topic_map = _topic_query_map_ko()
    query = f"{region_name} {topic_map.get(topic, topic)}"
    url = f"https://news.google.com/rss/search?q={quote_plus(query)}&hl=ko&gl=KR&ceid=KR:ko"
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; FurnitureDashboard/1.0; +https://github.com/furniture-dashboard)",
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
    }

    with httpx.Client(timeout=15.0, follow_redirects=True) as client:
        response = client.get(url, headers=headers)
        if response.status_code != 200:
            return []
        text = response.text

    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return []

    result: list[NormalizedNews] = []
    for item in root.findall("./channel/item"):
        title = _clean_text(item.findtext("title", default=""))
        article_url = (item.findtext("link", default="") or "").strip()
        source = _clean_text(item.findtext("source", default="Google News RSS")) or "Google News RSS"
        summary = _clean_text(item.findtext("description", default=""))
        published_raw = item.findtext("pubDate", default="")
        published_at = _parse_naver_date(published_raw)
        if published_at < from_date or published_at > to_date:
            continue
        if not title or not article_url:
            continue

        result.append(
            NormalizedNews(
                title=title,
                source=source,
                url=article_url,
                summary=summary or f"{region_name} {topic} 관련 뉴스",
                published_at=published_at,
            )
        )
    return result


def _fetch_from_naver(
    region_name: str,
    topic: str,
    from_date: datetime,
    to_date: datetime,
) -> list[NormalizedNews]:
    if not settings.naver_client_id or not settings.naver_client_secret:
        return []

    topic_map = {
        "living": "리빙 인테리어 가구 가구매장 이사",
        "real_estate": "부동산 주거 아파트 분양 입주 집값",
        "housing_development": "부동산개발 주거단지조성 주거단지 아파트분양 입주 신축",
        "regional_economy": "경제 상권 소비 고용 매출 경기 소비동향 창업 영업 지역발전",
    }
    query = f"{region_name} {topic_map.get(topic, topic)}"

    headers = {
        "X-Naver-Client-Id": settings.naver_client_id,
        "X-Naver-Client-Secret": settings.naver_client_secret,
    }
    params = {"query": query, "display": 50, "sort": "date"}

    with httpx.Client(timeout=15.0) as client:
        response = client.get(
            "https://openapi.naver.com/v1/search/news.json",
            headers=headers,
            params=params,
        )
        if response.status_code != 200:
            return []

        items = response.json().get("items", [])

    result: list[NormalizedNews] = []
    for item in items:
        published_at = _parse_naver_date(item.get("pubDate", ""))
        if published_at < from_date or published_at > to_date:
            continue
        title = _clean_text(item.get("title", ""))
        summary = _clean_text(item.get("description", ""))
        url = item.get("originallink") or item.get("link")
        if not title or not url:
            continue
        result.append(
            NormalizedNews(
                title=title,
                source="naver_news",
                url=url,
                summary=summary or f"{region_name} {topic} 관련 뉴스",
                published_at=published_at,
            )
        )
    return result


def _fetch_from_newsapi(
    region_name: str,
    topic: str,
    from_date: datetime,
    to_date: datetime,
) -> list[NormalizedNews]:
    if not settings.newsapi_key:
        return []

    topic_map = {
        "living": "furniture OR interior OR living OR home",
        "real_estate": "real estate OR housing OR development",
        "housing_development": "housing development OR residential complex OR real estate",
        "regional_economy": "economy OR consumption OR employment OR retail OR growth OR regional",
    }
    q = f"{region_name} ({topic_map.get(topic, topic)})"
    params: dict[str, Any] = {
        "q": q,
        "from": from_date.isoformat(),
        "to": to_date.isoformat(),
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": 50,
        "apiKey": settings.newsapi_key,
    }

    with httpx.Client(timeout=15.0) as client:
        response = client.get("https://newsapi.org/v2/everything", params=params)
        if response.status_code != 200:
            return []
        articles = response.json().get("articles", [])

    result: list[NormalizedNews] = []
    for article in articles:
        published_at_str = article.get("publishedAt", "")
        try:
            published_at = datetime.fromisoformat(published_at_str.replace("Z", "+00:00"))
            if published_at.tzinfo:
                published_at = published_at.astimezone(timezone.utc).replace(tzinfo=None)
        except Exception:  # noqa: BLE001
            published_at = datetime.utcnow()

        title = article.get("title") or ""
        url = article.get("url") or ""
        summary = article.get("description") or ""
        if not title or not url:
            continue
        result.append(
            NormalizedNews(
                title=title.strip(),
                source=(article.get("source") or {}).get("name") or "newsapi",
                url=url.strip(),
                summary=summary.strip() or f"{region_name} {topic} 관련 뉴스",
                published_at=published_at,
            )
        )
    return result
