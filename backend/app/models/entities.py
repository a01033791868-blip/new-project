from sqlalchemy import Column, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship
from app.db.base import Base


class Region(Base):
    __tablename__ = "regions"

    code = Column(String(20), primary_key=True)
    name_ko = Column(String(30), nullable=False, unique=True)
    sido_code = Column(String(4), nullable=False, unique=True, index=True)


class RegionDemographics(Base):
    __tablename__ = "region_demographics"

    id = Column(Integer, primary_key=True, index=True)
    region_code = Column(String(20), ForeignKey("regions.code"), nullable=False, index=True)
    population = Column(Integer, nullable=False)
    households = Column(Integer, nullable=False)
    age_0_19 = Column(Float, nullable=False)
    age_20_39 = Column(Float, nullable=False)
    age_40_59 = Column(Float, nullable=False)
    age_60_plus = Column(Float, nullable=False)
    as_of = Column(Date, nullable=False, index=True)

    region = relationship("Region")


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id = Column(Integer, primary_key=True, index=True)
    region_code = Column(String(20), ForeignKey("regions.code"), nullable=False, index=True)
    topic = Column(String(30), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    source = Column(String(120), nullable=False)
    published_at = Column(DateTime, nullable=False, index=True)
    url = Column(String(1000), nullable=False, unique=True)
    normalized_url = Column(String(1000), nullable=False, index=True)
    summary = Column(Text, nullable=False)
    title_hash = Column(String(64), nullable=False, index=True)
    quality_score = Column(Float, nullable=False, default=0.0, index=True)
    region_match_score = Column(Float, nullable=False, default=0.0, index=True)
    topic_match_score = Column(Float, nullable=False, default=0.0, index=True)
    filter_reason = Column(Text, nullable=True)
    raw_payload_hash = Column(String(64), nullable=False, index=True)


class DeskerSale(Base):
    __tablename__ = "desker_sales"

    id = Column(Integer, primary_key=True, index=True)
    region_code = Column(String(20), ForeignKey("regions.code"), nullable=False, index=True)
    sales_date = Column(Date, nullable=False, index=True)
    sales_amount = Column(Float, nullable=False)
    year = Column(Integer, nullable=False, index=True, default=0)
    quarter = Column(Integer, nullable=True)
    product_category = Column(String(100), nullable=False, default="unknown", index=True)
    store_count = Column(Integer, nullable=True)
    upload_batch_id = Column(String(64), nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now())


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    region_code = Column(String(20), ForeignKey("regions.code"), nullable=False, index=True)
    period_from = Column(Date, nullable=False)
    period_to = Column(Date, nullable=False)
    strategy_text = Column(Text, nullable=False)
    growth_potential_text = Column(Text, nullable=False)
    next_plan_text = Column(Text, nullable=False)
    overview_text = Column(Text, nullable=False, default="")
    characteristics_text = Column(Text, nullable=False, default="")
    evidence_news_ids = Column(Text, nullable=False)
    citations_json = Column(Text, nullable=False, default="[]")
    report_version = Column(String(20), nullable=False, default="v1")
    inputs_hash = Column(String(64), nullable=False, index=True)
    template_version = Column(String(20), nullable=False, default="v1")
    generated_at = Column(DateTime, server_default=func.now())


class SalesUploadBatch(Base):
    __tablename__ = "sales_upload_batches"

    id = Column(String(64), primary_key=True)
    filename = Column(String(255), nullable=False)
    uploaded_at = Column(DateTime, server_default=func.now())
    uploaded_by = Column(String(120), nullable=True)
    total_rows = Column(Integer, nullable=False, default=0)
    valid_rows = Column(Integer, nullable=False, default=0)
    invalid_rows = Column(Integer, nullable=False, default=0)


class SalesUploadError(Base):
    __tablename__ = "sales_upload_errors"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(String(64), ForeignKey("sales_upload_batches.id"), nullable=False, index=True)
    row_number = Column(Integer, nullable=False)
    column_name = Column(String(50), nullable=False)
    reason_code = Column(String(50), nullable=False)
    reason_detail = Column(Text, nullable=False)
    raw_value = Column(Text, nullable=True)

    batch = relationship("SalesUploadBatch")
