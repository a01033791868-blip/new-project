from datetime import date, datetime, time
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models import NewsArticle
from app.schemas import NewsOut, NewsSyncOut
from app.services.news_ingestion import sync_news
from app.utils.date_window import clamp_two_year_window

router = APIRouter(prefix="/regions/{region_code}/news", tags=["news"])
sync_router = APIRouter(prefix="/news", tags=["news"])


@router.get("", response_model=list[NewsOut])
def list_news(
    region_code: str,
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    topic: str | None = Query(default=None),
    source: str | None = Query(default=None),
    include_quality: bool = Query(default=False),
    auto_collect: bool = Query(default=True),
    min_quality_score: float | None = Query(default=None),
    db: Session = Depends(get_db),
):
    from_date, to_date = clamp_two_year_window(from_date, to_date)
    effective_quality = max(0.0, min_quality_score) if min_quality_score is not None else 0.0

    def _run_query() -> list[NewsArticle]:
        query = db.query(NewsArticle).filter(
            NewsArticle.region_code == region_code,
            NewsArticle.published_at >= datetime.combine(from_date, time.min),
            NewsArticle.published_at <= datetime.combine(to_date, time.max),
            func.coalesce(NewsArticle.quality_score, 0.0) >= effective_quality,
        )
        if topic:
            query = query.filter(NewsArticle.topic == topic)
        if source:
            query = query.filter(NewsArticle.source == source)
        return query.order_by(NewsArticle.published_at.desc()).all()

    rows = _run_query()
    only_sample_rows = bool(rows) and all((row.source or "").strip().lower() == "sample_source" for row in rows)
    if auto_collect and (not rows or only_sample_rows):
        sync_news(db, from_date=from_date, to_date=to_date, region_code=region_code)
        rows = _run_query()

    if include_quality:
        return rows

    return [
        NewsOut(
            id=row.id,
            region_code=row.region_code,
            topic=row.topic,
            title=row.title,
            source=row.source,
            published_at=row.published_at,
            url=row.url,
            normalized_url=row.normalized_url,
            summary=row.summary,
            quality_score=row.quality_score,
            region_match_score=None,
            topic_match_score=None,
        )
        for row in rows
    ]


@sync_router.post("/sync", response_model=NewsSyncOut)
def sync_news_endpoint(
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    region_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    from_date, to_date = clamp_two_year_window(from_date, to_date)
    return sync_news(db, from_date=from_date, to_date=to_date, region_code=region_code)


@sync_router.post("/collect", response_model=NewsSyncOut)
def collect_news_endpoint(
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    region_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    from_date, to_date = clamp_two_year_window(from_date, to_date)
    return sync_news(db, from_date=from_date, to_date=to_date, region_code=region_code)
