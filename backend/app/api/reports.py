from datetime import datetime
import hashlib
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models import NewsArticle, Report
from app.schemas import ReportGenerateIn, ReportOut
from app.services.report_builder import build_report_sections
from app.utils.date_window import clamp_two_year_window

router = APIRouter(prefix="/reports", tags=["reports"])


def _normalize_citations(raw: str | dict | list | None) -> dict[str, list[str]]:
    if raw is None:
        return {}

    parsed = raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return {}

    if not isinstance(parsed, dict):
        return {}

    normalized: dict[str, list[str]] = {}
    for key, value in parsed.items():
        if not isinstance(key, str):
            continue
        if isinstance(value, list):
            normalized[key] = [str(v) for v in value if v is not None]
        elif value is None:
            normalized[key] = []
        else:
            normalized[key] = [str(value)]
    return normalized


@router.post("/generate", response_model=ReportOut)
def generate_report(payload: ReportGenerateIn, db: Session = Depends(get_db)):
    start, end = clamp_two_year_window(payload.period_from, payload.period_to)
    report_version = "v3"
    inputs_hash = hashlib.sha256(
        f"{payload.region_code}|{start.isoformat()}|{end.isoformat()}|{payload.report_template_version}|{payload.min_evidence_count}|{report_version}".encode()
    ).hexdigest()

    cached = db.query(Report).filter(Report.inputs_hash == inputs_hash).order_by(Report.id.desc()).first()
    if cached:
        evidence_ids = json.loads(cached.evidence_news_ids)
        citations = _normalize_citations(cached.citations_json)
        return ReportOut(
            id=cached.id,
            region_code=cached.region_code,
            period_from=cached.period_from,
            period_to=cached.period_to,
            overview_text=cached.overview_text or "",
            characteristics_text=cached.characteristics_text or "",
            strategy_text=cached.strategy_text,
            growth_potential_text=cached.growth_potential_text,
            next_plan_text=cached.next_plan_text,
            evidence_news_ids=evidence_ids,
            evidence_summary=evidence_summary_from_ids(db, evidence_ids),
            citations=citations,
            report_version=cached.report_version or report_version,
            generation_inputs_hash=cached.inputs_hash or "",
            template_version=cached.template_version or "v1",
            generated_at=cached.generated_at or datetime.utcnow(),
        )

    overview, characteristics, strategy, growth, next_plan, evidence_ids, evidence_summary, citations = build_report_sections(
        db,
        payload.region_code,
        start,
        end,
        min_evidence_count=payload.min_evidence_count,
    )

    report = Report(
        region_code=payload.region_code,
        period_from=start,
        period_to=end,
        overview_text=overview,
        characteristics_text=characteristics,
        strategy_text=strategy,
        growth_potential_text=growth,
        next_plan_text=next_plan,
        evidence_news_ids=json.dumps(evidence_ids),
        citations_json=json.dumps(citations),
        report_version=report_version,
        inputs_hash=inputs_hash,
        template_version=payload.report_template_version,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return ReportOut(
        id=report.id,
        region_code=report.region_code,
        period_from=report.period_from,
        period_to=report.period_to,
        overview_text=report.overview_text or "",
        characteristics_text=report.characteristics_text or "",
        strategy_text=report.strategy_text,
        growth_potential_text=report.growth_potential_text,
        next_plan_text=report.next_plan_text,
        evidence_news_ids=evidence_ids,
        evidence_summary=evidence_summary,
        citations=citations,
        report_version=report.report_version or "v1",
        generation_inputs_hash=report.inputs_hash or "",
        template_version=report.template_version or "v1",
        generated_at=report.generated_at or datetime.utcnow(),
    )


@router.get("/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db)):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    evidence_ids = json.loads(report.evidence_news_ids)
    evidence_summary = evidence_summary_from_ids(db, evidence_ids)
    citations = _normalize_citations(report.citations_json)
    return ReportOut(
        id=report.id,
        region_code=report.region_code,
        period_from=report.period_from,
        period_to=report.period_to,
        overview_text=report.overview_text or "",
        characteristics_text=report.characteristics_text or "",
        strategy_text=report.strategy_text,
        growth_potential_text=report.growth_potential_text,
        next_plan_text=report.next_plan_text,
        evidence_news_ids=evidence_ids,
        evidence_summary=evidence_summary,
        citations=citations,
        report_version=report.report_version or "v1",
        generation_inputs_hash=report.inputs_hash or "",
        template_version=report.template_version or "v1",
        generated_at=report.generated_at,
    )


def evidence_summary_from_ids(db: Session, evidence_ids: list[int]) -> list[dict]:
    evidence_rows = (
        db.query(NewsArticle)
        .filter(NewsArticle.id.in_(evidence_ids))
        .order_by(NewsArticle.published_at.desc())
        .all()
        if evidence_ids
        else []
    )
    return [
        {
            "id": row.id,
            "title": row.title,
            "source": row.source,
            "published_at": row.published_at,
        }
        for row in evidence_rows
    ]
