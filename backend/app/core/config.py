from pydantic import BaseModel
import os


class Settings(BaseModel):
    app_name: str = "Furniture Market Dashboard API"
    database_url: str = os.getenv(
        "DATABASE_URL",
        "sqlite:////tmp/app.db" if os.getenv("VERCEL") == "1" else "sqlite:///./app.db",
    )
    cors_origins: str = os.getenv("CORS_ORIGINS", "http://localhost:3000")
    report_default_window_days: int = 1825  # 5년
    news_provider: str = os.getenv("NEWS_PROVIDER", "serpapi")
    serpapi_key: str = os.getenv("SERPAPI_KEY", "")
    google_api_key: str = os.getenv("GOOGLE_API_KEY", "")
    google_cse_id: str = os.getenv("GOOGLE_CSE_ID", "")
    naver_client_id: str = os.getenv("NAVER_CLIENT_ID", "")
    naver_client_secret: str = os.getenv("NAVER_CLIENT_SECRET", "")
    newsapi_key: str = os.getenv("NEWSAPI_KEY", "")
    news_sync_on_startup: bool = os.getenv("NEWS_SYNC_ON_STARTUP", "false").lower() == "true"
    news_sync_enabled: bool = os.getenv("NEWS_SYNC_ENABLED", "false").lower() == "true"
    news_sync_interval_minutes: int = int(os.getenv("NEWS_SYNC_INTERVAL_MINUTES", "720"))
    news_sync_lookback_days: int = int(os.getenv("NEWS_SYNC_LOOKBACK_DAYS", "2"))
    news_min_quality_score: float = float(os.getenv("NEWS_MIN_QUALITY_SCORE", "0.40"))
    news_region_match_min_score: float = float(os.getenv("NEWS_REGION_MATCH_MIN_SCORE", "0.15"))
    news_topic_match_min_score: float = float(os.getenv("NEWS_TOPIC_MATCH_MIN_SCORE", "0.05"))
    news_exclude_patterns: str = os.getenv(
        "NEWS_EXCLUDE_PATTERNS",
        "광고,이벤트,협찬,프로모션,체험단",
    )
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


settings = Settings()
