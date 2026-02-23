from datetime import date, datetime, timedelta
import hashlib
from sqlalchemy.orm import Session
from app.models import Region, RegionDemographics, NewsArticle
from app.services.news_provider import canonicalize_url


REGIONS = [
    ("seoul", "서울", "11"),
    ("gyeonggi", "경기", "41"),
    ("incheon", "인천", "28"),
    ("busan", "부산", "26"),
    ("daegu", "대구", "27"),
    ("ulsan", "울산", "31"),
    ("daejeon", "대전", "30"),
    ("gwangju", "광주", "29"),
]

DEMOGRAPHICS = {
    "seoul": (9334953, 4475726, 14.2, 31.7, 30.9, 23.2),
    "gyeonggi": (13626196, 5610470, 18.1, 30.3, 31.2, 20.4),
    "incheon": (2999127, 1265710, 16.8, 29.4, 31.1, 22.7),
    "busan": (3300121, 1498321, 12.8, 26.2, 32.4, 28.6),
    "daegu": (2369872, 1032222, 14.1, 27.8, 32.8, 25.3),
    "ulsan": (1101000, 480000, 15.0, 28.9, 33.4, 22.7),
    "daejeon": (1452368, 659210, 15.5, 30.6, 31.5, 22.4),
    "gwangju": (1431255, 634501, 15.2, 28.7, 31.7, 24.4),
}


def seed_regions_and_demographics(db: Session) -> None:
    for code, name, sido_code in REGIONS:
        row = db.query(Region).filter(Region.code == code).first()
        if row is None:
            db.add(Region(code=code, name_ko=name, sido_code=sido_code))
            continue
        if not row.sido_code:
            row.sido_code = sido_code
        if not row.name_ko:
            row.name_ko = name
    db.commit()

    as_of = date.today()
    for code, vals in DEMOGRAPHICS.items():
        row = (
            db.query(RegionDemographics)
            .filter(RegionDemographics.region_code == code)
            .order_by(RegionDemographics.as_of.desc())
            .first()
        )
        if row is not None:
            continue
        db.add(
            RegionDemographics(
                region_code=code,
                population=vals[0],
                households=vals[1],
                age_0_19=vals[2],
                age_20_39=vals[3],
                age_40_59=vals[4],
                age_60_plus=vals[5],
                as_of=as_of,
            )
        )
    db.commit()


def seed_news_if_empty(db: Session) -> None:
    if db.query(NewsArticle).count() > 0:
        return

    now = datetime.utcnow()
    for idx, (code, name, _) in enumerate(REGIONS):
        for topic in ("living", "real_estate", "housing_development", "regional_economy"):
            title = f"{name} {topic} 트렌드 분석 {idx + 1}"
            url = f"https://example.com/news/{code}/{topic}/{idx + 1}"
            payload_hash = hashlib.sha256(f"{title}|{url}".encode()).hexdigest()
            title_hash = hashlib.sha256(title.strip().lower().encode()).hexdigest()
            db.add(
                NewsArticle(
                    region_code=code,
                    topic=topic,
                    title=title,
                    source="sample_source",
                    published_at=now - timedelta(days=idx * 30),
                    url=url,
                    normalized_url=canonicalize_url(url),
                    summary=f"{name} 지역의 {topic} 관련 소비/주거 흐름 요약 데이터입니다.",
                    title_hash=title_hash,
                    quality_score=0.9,
                    region_match_score=1.0,
                    topic_match_score=1.0,
                    filter_reason=None,
                    raw_payload_hash=payload_hash,
                )
            )
    db.commit()
