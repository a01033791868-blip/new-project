from __future__ import annotations

from datetime import date, datetime, time, timedelta
import hashlib
import logging
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import NewsArticle, Region
from app.core.config import settings
from app.services.news_provider import assess_news_quality, canonicalize_url, fetch_news

logger = logging.getLogger(__name__)


def sync_news(
    db: Session,
    from_date: date,
    to_date: date,
    region_code: str | None = None,
) -> dict:
    start_dt = datetime.combine(from_date, time.min)
    end_dt = datetime.combine(to_date, time.max)

    regions_query = db.query(Region)
    if region_code:
        regions_query = regions_query.filter(Region.code == region_code)
    regions = regions_query.all()

    inserted = 0
    scanned = 0
    filtered_out = 0
    duplicate_skipped = 0
    quality_rejected = 0
    topics = ["living", "real_estate", "housing_development", "regional_economy"]
    by_source: dict[str, dict[str, int]] = {}

    existing_urls = set()
    existing_hashes = set()
    for row in db.query(NewsArticle.url, NewsArticle.normalized_url, NewsArticle.title_hash).all():
        for candidate in (row[0], row[1]):
            if candidate:
                existing_urls.add(candidate)
        if row[2]:
            existing_hashes.add(row[2])

    for region in regions:
        for topic in topics:
            items = fetch_news(region.name_ko, topic, start_dt, end_dt)
            scanned += len(items)
            for item in items:
                source_stats = by_source.setdefault(
                    item.source,
                    {
                        "source": item.source,
                        "scanned": 0,
                        "inserted": 0,
                        "filtered_out": 0,
                        "duplicate_skipped": 0,
                        "quality_rejected": 0,
                    },
                )
                source_stats["scanned"] += 1
                quality = assess_news_quality(region.name_ko, topic, item)
                if not quality.is_allowed:
                    filtered_out += 1
                    quality_rejected += 1
                    source_stats["filtered_out"] += 1
                    source_stats["quality_rejected"] += 1
                    continue

                if (
                    item.url in existing_urls
                    or quality.normalized_url in existing_urls
                    or quality.title_hash in existing_hashes
                ):
                    filtered_out += 1
                    duplicate_skipped += 1
                    source_stats["filtered_out"] += 1
                    source_stats["duplicate_skipped"] += 1
                    continue

                payload_hash = hashlib.sha256(f"{item.title}|{item.url}".encode()).hexdigest()
                db.add(
                    NewsArticle(
                        region_code=region.code,
                        topic=topic,
                        title=item.title,
                        source=item.source,
                        published_at=item.published_at,
                        url=item.url,
                        normalized_url=quality.normalized_url,
                        summary=item.summary,
                        title_hash=quality.title_hash,
                        quality_score=quality.quality_score,
                        region_match_score=quality.region_match_score,
                        topic_match_score=quality.topic_match_score,
                        filter_reason=quality.filter_reason,
                        raw_payload_hash=payload_hash,
                    )
                )
                existing_urls.add(item.url)
                existing_urls.add(quality.normalized_url)
                existing_hashes.add(quality.title_hash)
                inserted += 1
                source_stats["inserted"] += 1

    db.commit()
    return {
        "window_from": from_date.isoformat(),
        "window_to": to_date.isoformat(),
        "region_code": region_code,
        "inserted": inserted,
        "scanned": scanned,
        "filtered_out": filtered_out,
        "duplicate_skipped": duplicate_skipped,
        "quality_rejected": quality_rejected,
        "by_source": list(by_source.values()),
        "quality_thresholds": {
            "min_quality_score": settings.news_min_quality_score,
            "region_match_min_score": settings.news_region_match_min_score,
            "topic_match_min_score": settings.news_topic_match_min_score,
        },
    }


def backfill_news_metadata(db: Session) -> int:
    rows = (
        db.query(NewsArticle)
        .filter(
            (NewsArticle.normalized_url.is_(None))
            | (NewsArticle.normalized_url == "")
            | (NewsArticle.title_hash.is_(None))
            | (NewsArticle.title_hash == "")
            | (NewsArticle.quality_score.is_(None))
        )
        .all()
    )

    updated = 0
    for row in rows:
        normalized = canonicalize_url(row.url)
        if not normalized:
            normalized = row.url
        title_hash = hashlib.sha256((row.title or "").strip().lower().encode()).hexdigest()
        row.normalized_url = normalized
        row.title_hash = title_hash
        if row.quality_score is None:
            row.quality_score = 0.0
        if row.region_match_score is None:
            row.region_match_score = 0.0
        if row.topic_match_score is None:
            row.topic_match_score = 0.0
        updated += 1

    if updated:
        db.commit()
    return updated


def sync_recent_news_once() -> dict:
    today = date.today()
    from_date = today - timedelta(days=max(settings.news_sync_lookback_days, 1))
    db = SessionLocal()
    try:
        return sync_news(db, from_date=from_date, to_date=today)
    finally:
        db.close()


def run_scheduled_sync_loop() -> None:
    run_scheduled_sync_loop_with_stop()


def run_scheduled_sync_loop_with_stop(stop_event=None) -> None:
    interval = max(settings.news_sync_interval_minutes, 10)
    logger.info("news sync loop started: interval=%s min", interval)
    while True:
        if stop_event is not None and stop_event.is_set():
            logger.info("news sync loop stopping by signal")
            break
        try:
            result = sync_recent_news_once()
            logger.info("news sync result: %s", result)
        except Exception as exc:  # noqa: BLE001
            logger.exception("news sync failed: %s", exc)
        if stop_event is not None:
            stop_event.wait(interval * 60)
        else:
            import time as _time

            _time.sleep(interval * 60)
