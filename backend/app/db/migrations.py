from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def run_schema_migrations(engine: Engine) -> None:
    insp = inspect(engine)
    dialect = engine.dialect.name
    tables = set(insp.get_table_names())
    statements: list[str] = []
    index_statements: list[str] = []

    if "news_articles" in tables:
        existing_columns = {c["name"] for c in insp.get_columns("news_articles")}
        if "normalized_url" not in existing_columns:
            statements.append("ALTER TABLE news_articles ADD COLUMN normalized_url VARCHAR(1000)")
        if "title_hash" not in existing_columns:
            statements.append("ALTER TABLE news_articles ADD COLUMN title_hash VARCHAR(64)")
        if "quality_score" not in existing_columns:
            statements.append("ALTER TABLE news_articles ADD COLUMN quality_score FLOAT DEFAULT 0.0")
        if "region_match_score" not in existing_columns:
            statements.append("ALTER TABLE news_articles ADD COLUMN region_match_score FLOAT DEFAULT 0.0")
        if "topic_match_score" not in existing_columns:
            statements.append("ALTER TABLE news_articles ADD COLUMN topic_match_score FLOAT DEFAULT 0.0")
        if "filter_reason" not in existing_columns:
            statements.append("ALTER TABLE news_articles ADD COLUMN filter_reason TEXT")

        index_statements.extend(
            [
                "CREATE INDEX IF NOT EXISTS ix_news_articles_normalized_url ON news_articles (normalized_url)",
                "CREATE INDEX IF NOT EXISTS ix_news_articles_title_hash ON news_articles (title_hash)",
                "CREATE INDEX IF NOT EXISTS ix_news_articles_quality_score ON news_articles (quality_score)",
                "CREATE INDEX IF NOT EXISTS ix_news_articles_region_match_score ON news_articles (region_match_score)",
                "CREATE INDEX IF NOT EXISTS ix_news_articles_topic_match_score ON news_articles (topic_match_score)",
            ]
        )

    if "reports" in tables:
        report_columns = {c["name"] for c in insp.get_columns("reports")}
        if "report_version" not in report_columns:
            statements.append("ALTER TABLE reports ADD COLUMN report_version VARCHAR(20) DEFAULT 'v1'")
        if "inputs_hash" not in report_columns:
            statements.append("ALTER TABLE reports ADD COLUMN inputs_hash VARCHAR(64)")
        if "template_version" not in report_columns:
            statements.append("ALTER TABLE reports ADD COLUMN template_version VARCHAR(20) DEFAULT 'v1'")
        if "overview_text" not in report_columns:
            statements.append("ALTER TABLE reports ADD COLUMN overview_text TEXT DEFAULT ''")
        if "characteristics_text" not in report_columns:
            statements.append("ALTER TABLE reports ADD COLUMN characteristics_text TEXT DEFAULT ''")
        if "citations_json" not in report_columns:
            statements.append("ALTER TABLE reports ADD COLUMN citations_json TEXT DEFAULT '[]'")
        index_statements.append("CREATE INDEX IF NOT EXISTS ix_reports_inputs_hash ON reports (inputs_hash)")

    if "regions" in tables:
        region_columns = {c["name"] for c in insp.get_columns("regions")}
        if "sido_code" not in region_columns:
            statements.append("ALTER TABLE regions ADD COLUMN sido_code VARCHAR(4)")

    if "desker_sales" in tables:
        sales_columns = {c["name"] for c in insp.get_columns("desker_sales")}
        if "year" not in sales_columns:
            statements.append("ALTER TABLE desker_sales ADD COLUMN year INTEGER DEFAULT 0")
        if "quarter" not in sales_columns:
            statements.append("ALTER TABLE desker_sales ADD COLUMN quarter INTEGER")
        if "product_category" not in sales_columns:
            statements.append("ALTER TABLE desker_sales ADD COLUMN product_category VARCHAR(100) DEFAULT 'unknown'")
        if "store_count" not in sales_columns:
            statements.append("ALTER TABLE desker_sales ADD COLUMN store_count INTEGER")
        index_statements.extend(
            [
                "CREATE INDEX IF NOT EXISTS ix_desker_sales_year ON desker_sales (year)",
                "CREATE INDEX IF NOT EXISTS ix_desker_sales_product_category ON desker_sales (product_category)",
            ]
        )

    if "sales_upload_batches" not in tables:
        statements.append(
            """
            CREATE TABLE IF NOT EXISTS sales_upload_batches (
                id VARCHAR(64) PRIMARY KEY,
                filename VARCHAR(255) NOT NULL,
                uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                uploaded_by VARCHAR(120),
                total_rows INTEGER NOT NULL DEFAULT 0,
                valid_rows INTEGER NOT NULL DEFAULT 0,
                invalid_rows INTEGER NOT NULL DEFAULT 0
            )
            """
        )

    if "sales_upload_errors" not in tables:
        statements.append(
            """
            CREATE TABLE IF NOT EXISTS sales_upload_errors (
                id INTEGER PRIMARY KEY,
                batch_id VARCHAR(64) NOT NULL,
                row_number INTEGER NOT NULL,
                column_name VARCHAR(50) NOT NULL,
                reason_code VARCHAR(50) NOT NULL,
                reason_detail TEXT NOT NULL,
                raw_value TEXT,
                FOREIGN KEY(batch_id) REFERENCES sales_upload_batches(id)
            )
            """
        )
        index_statements.extend(
            [
                "CREATE INDEX IF NOT EXISTS ix_sales_upload_errors_batch_id ON sales_upload_errors (batch_id)",
                "CREATE INDEX IF NOT EXISTS ix_sales_upload_errors_id ON sales_upload_errors (id)",
            ]
        )

    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))

        if "news_articles" in tables:
            # Backfill nulls introduced by additive migrations.
            conn.execute(text("UPDATE news_articles SET normalized_url = COALESCE(normalized_url, url)"))
            conn.execute(text("UPDATE news_articles SET title_hash = COALESCE(title_hash, raw_payload_hash)"))
            conn.execute(text("UPDATE news_articles SET quality_score = COALESCE(quality_score, 0.0)"))
            conn.execute(text("UPDATE news_articles SET region_match_score = COALESCE(region_match_score, 0.0)"))
            conn.execute(text("UPDATE news_articles SET topic_match_score = COALESCE(topic_match_score, 0.0)"))

        if "reports" in tables:
            conn.execute(text("UPDATE reports SET report_version = COALESCE(report_version, 'v1')"))
            conn.execute(text("UPDATE reports SET template_version = COALESCE(template_version, 'v1')"))
            conn.execute(text("UPDATE reports SET inputs_hash = COALESCE(inputs_hash, '')"))
            conn.execute(text("UPDATE reports SET overview_text = COALESCE(overview_text, '')"))
            conn.execute(text("UPDATE reports SET characteristics_text = COALESCE(characteristics_text, '')"))
            conn.execute(text("UPDATE reports SET citations_json = COALESCE(citations_json, '[]')"))

        if "regions" in tables:
            conn.execute(
                text(
                    """
                    UPDATE regions
                    SET sido_code = CASE code
                        WHEN 'seoul' THEN '11'
                        WHEN 'incheon' THEN '28'
                        WHEN 'gyeonggi' THEN '41'
                        WHEN 'daejeon' THEN '30'
                        WHEN 'daegu' THEN '27'
                        WHEN 'busan' THEN '26'
                        WHEN 'gwangju' THEN '29'
                        WHEN 'ulsan' THEN '31'
                        ELSE COALESCE(sido_code, '')
                    END
                    WHERE COALESCE(sido_code, '') = ''
                    """
                )
            )

        if "desker_sales" in tables:
            year_expr = (
                "CAST(strftime('%Y', sales_date) AS INTEGER)"
                if dialect == "sqlite"
                else "CAST(EXTRACT(YEAR FROM sales_date) AS INTEGER)"
            )
            conn.execute(text(f"UPDATE desker_sales SET year = COALESCE(NULLIF(year, 0), {year_expr})"))
            conn.execute(text("UPDATE desker_sales SET product_category = COALESCE(NULLIF(product_category, ''), 'unknown')"))

        for stmt in index_statements:
            conn.execute(text(stmt))
