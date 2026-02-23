from datetime import date, datetime
from pydantic import BaseModel, ConfigDict


class RegionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    code: str
    name_ko: str
    sido_code: str


class DemographicsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    region_code: str
    population: int
    households: int
    age_0_19: float
    age_20_39: float
    age_40_59: float
    age_60_plus: float
    as_of: date


class NewsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    region_code: str
    topic: str
    title: str
    source: str
    published_at: datetime
    url: str
    normalized_url: str | None = None
    summary: str
    quality_score: float | None = None
    region_match_score: float | None = None
    topic_match_score: float | None = None


class NewsSyncSourceStatsOut(BaseModel):
    source: str
    scanned: int
    inserted: int
    filtered_out: int
    duplicate_skipped: int
    quality_rejected: int


class NewsSyncOut(BaseModel):
    window_from: date
    window_to: date
    region_code: str | None = None
    inserted: int
    scanned: int
    filtered_out: int
    duplicate_skipped: int
    quality_rejected: int
    by_source: list[NewsSyncSourceStatsOut]
    quality_thresholds: dict[str, float]


class SalesSummaryOut(BaseModel):
    region_code: str
    total_sales: float
    tx_count: int
    period_from: date
    period_to: date


class ReportGenerateIn(BaseModel):
    region_code: str
    period_from: date
    period_to: date
    report_template_version: str = "v1"
    min_evidence_count: int = 3


class ReportEvidenceSummaryOut(BaseModel):
    id: int
    title: str
    source: str
    published_at: datetime


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    region_code: str
    period_from: date
    period_to: date
    overview_text: str
    characteristics_text: str
    strategy_text: str
    growth_potential_text: str
    next_plan_text: str
    evidence_news_ids: list[int]
    evidence_summary: list[ReportEvidenceSummaryOut]
    citations: dict[str, list[str]]
    report_version: str
    generation_inputs_hash: str
    template_version: str
    generated_at: datetime


class SalesUploadErrorOut(BaseModel):
    row_number: int
    column: str
    reason: str
    raw_value: str | None = None


class SalesUploadOut(BaseModel):
    uploaded: int
    rejected: int
    errors: list[SalesUploadErrorOut]
    batch_id: str


class SalesSeriesPointOut(BaseModel):
    key: str
    sales: float
    tx_count: int


class SalesDimensionSummaryOut(BaseModel):
    region_code: str
    by_year: list[SalesSeriesPointOut]
    by_product_category: list[SalesSeriesPointOut]
