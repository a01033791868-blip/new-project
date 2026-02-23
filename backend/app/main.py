from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import threading
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine, SessionLocal
from app.db.migrations import run_schema_migrations
from app.api import regions, news, sales, reports
from app.services.seed import seed_regions_and_demographics, seed_news_if_empty
from app.services.news_ingestion import (
    backfill_news_metadata,
    run_scheduled_sync_loop_with_stop,
    sync_recent_news_once,
)


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)
    run_schema_migrations(engine)
    db = SessionLocal()
    try:
        seed_regions_and_demographics(db)
        seed_news_if_empty(db)
        backfill_news_metadata(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.news_sync_stop_event = threading.Event()
    app.state.news_sync_thread = None

    initialize_database()

    if settings.news_sync_on_startup:
        sync_recent_news_once()
    if settings.news_sync_enabled:
        thread = threading.Thread(
            target=run_scheduled_sync_loop_with_stop,
            kwargs={"stop_event": app.state.news_sync_stop_event},
            daemon=True,
        )
        app.state.news_sync_thread = thread
        thread.start()

    try:
        yield
    finally:
        stop_event = getattr(app.state, "news_sync_stop_event", None)
        thread = getattr(app.state, "news_sync_thread", None)
        if stop_event is not None:
            stop_event.set()
        if thread is not None and thread.is_alive():
            thread.join(timeout=2)


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {"status": "ok"}


app.include_router(regions.router)
app.include_router(news.router)
app.include_router(news.sync_router)
app.include_router(sales.router)
app.include_router(reports.router)
