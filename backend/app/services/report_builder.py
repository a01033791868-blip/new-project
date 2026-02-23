from __future__ import annotations

from datetime import datetime, time
import json

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import DeskerSale, NewsArticle, Region, RegionDemographics


def _dominant_age_segment(dem: RegionDemographics | None) -> str:
    if not dem:
        return "연령 데이터 없음"
    buckets = {
        "0-19": dem.age_0_19,
        "20-39": dem.age_20_39,
        "40-59": dem.age_40_59,
        "60+": dem.age_60_plus,
    }
    return max(buckets.items(), key=lambda item: item[1])[0]


def _top_topic(news: list[NewsArticle]) -> str:
    labels = {
        "living": "리빙/가구",
        "real_estate": "부동산/주거",
        "housing_development": "주거개발",
        "regional_economy": "지역경제",
    }
    counts: dict[str, int] = {}
    for row in news:
        key = row.topic or "etc"
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return "근거 뉴스 부족"
    topic = max(counts.items(), key=lambda item: item[1])[0]
    return labels.get(topic, "기타")


def _generate_with_llm(prompt: str) -> dict[str, str] | None:
    if not settings.openai_api_key:
        return None

    payload = {
        "model": settings.openai_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "당신은 지역 상권/가구시장 전략 컨설턴트다. "
                    "반드시 JSON만 출력하고 과장 없이 근거 중심으로 작성한다. "
                    "지역의 고유 특성, 차별화 포인트, 향후 발전 가능성을 명확히 드러낸다."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }

    try:
        with httpx.Client(timeout=30.0) as client:
            res = client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
            if res.status_code != 200:
                return None
            content = res.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            required = ["overview", "characteristics", "strategy", "growth", "future_plan"]
            if all(k in parsed for k in required):
                return {
                    "overview": str(parsed["overview"]),
                    "characteristics": str(parsed["characteristics"]),
                    "strategy": str(parsed["strategy"]),
                    "growth": str(parsed["growth"]),
                    "future_plan": str(parsed["future_plan"]),
                }
    except Exception:  # noqa: BLE001
        return None

    return None


def build_report_sections(
    db: Session,
    region_code: str,
    period_from,
    period_to,
    min_evidence_count: int = 3,
):
    region = db.query(Region).filter(Region.code == region_code).first()
    dem = (
        db.query(RegionDemographics)
        .filter(RegionDemographics.region_code == region_code)
        .order_by(RegionDemographics.as_of.desc())
        .first()
    )

    sales_total, tx_count = (
        db.query(func.coalesce(func.sum(DeskerSale.sales_amount), 0.0), func.count(DeskerSale.id))
        .filter(
            DeskerSale.region_code == region_code,
            DeskerSale.sales_date >= period_from,
            DeskerSale.sales_date <= period_to,
        )
        .one()
    )

    category_rows = (
        db.query(DeskerSale.product_category, func.coalesce(func.sum(DeskerSale.sales_amount), 0.0))
        .filter(
            DeskerSale.region_code == region_code,
            DeskerSale.sales_date >= period_from,
            DeskerSale.sales_date <= period_to,
        )
        .group_by(DeskerSale.product_category)
        .order_by(func.sum(DeskerSale.sales_amount).desc())
        .limit(3)
        .all()
    )

    news = (
        db.query(NewsArticle)
        .filter(
            NewsArticle.region_code == region_code,
            NewsArticle.published_at >= datetime.combine(period_from, time.min),
            NewsArticle.published_at <= datetime.combine(period_to, time.max),
            func.coalesce(NewsArticle.quality_score, 0.0) >= settings.news_min_quality_score,
        )
        .order_by(NewsArticle.published_at.desc())
        .limit(8)
        .all()
    )

    region_name = region.name_ko if region else region_code
    top_categories = ", ".join([f"{name}({total:,.0f})" for name, total in category_rows if name]) or "데이터 없음"
    dominant_age = _dominant_age_segment(dem)
    top_topic_label = _top_topic(news)
    housing_dev_count = sum(1 for n in news if n.topic == "housing_development")
    regional_economy_count = sum(1 for n in news if n.topic == "regional_economy")

    evidence_ids = [n.id for n in news]
    evidence_summary = [
        {
            "id": n.id,
            "title": n.title,
            "source": n.source,
            "published_at": n.published_at,
        }
        for n in news
    ]
    evidence_links = [n.url for n in news]

    prompt = (
        "아래 데이터를 근거로 한국어 분석 보고서를 작성하라. JSON 키는 overview, characteristics, strategy, growth, future_plan. "
        "각 섹션은 3~5문장. 지역 고유 특성/차별화 포인트/향후 발전 가능성에 초점을 두고, 실행 제안을 구체적으로 제시하라.\n"
        f"지역: {region_name}\n"
        f"인구: {dem.population if dem else 'N/A'}, 세대수: {dem.households if dem else 'N/A'}\n"
        f"연령구성: 0-19 {dem.age_0_19 if dem else 'N/A'}%, 20-39 {dem.age_20_39 if dem else 'N/A'}%, 40-59 {dem.age_40_59 if dem else 'N/A'}%, 60+ {dem.age_60_plus if dem else 'N/A'}%\n"
        f"핵심 연령대: {dominant_age}\n"
        f"기간 매출합: {sales_total:,.0f}, 거래수: {tx_count}, 상위제품군: {top_categories}\n"
        f"최근 뉴스 수: {len(news)}, 주요 뉴스 축: {top_topic_label}\n"
        f"주거개발 이슈 수: {housing_dev_count}, 지역경제 이슈 수: {regional_economy_count}\n"
        "뉴스 제목들:\n"
        + "\n".join([f"- {n.title}" for n in news])
    )

    llm_sections = _generate_with_llm(prompt)

    if llm_sections:
        overview = llm_sections["overview"]
        characteristics = llm_sections["characteristics"]
        strategy = llm_sections["strategy"]
        growth = llm_sections["growth"]
        future_plan = llm_sections["future_plan"]
    else:
        overview = (
            f"{region_name}은 인구 {dem.population if dem else 'N/A'}명, 세대수 {dem.households if dem else 'N/A'}세대 규모의 시도 상권으로, "
            f"핵심 연령대는 {dominant_age}입니다. 이 연령 구조는 지역 내 주거·생활 소비 패턴과 가구 구매 방식에 직접적인 영향을 주며, "
            "브랜드가 고객 여정을 설계할 때 우선 고려해야 할 기초 수요 지표입니다."
        )
        characteristics = (
            f"최근 뉴스 {len(news)}건 중 주요 축은 {top_topic_label}이며, 지역경제({regional_economy_count}건)와 "
            f"주거개발({housing_dev_count}건) 이슈가 함께 나타납니다. 이는 {region_name}의 고유한 수요 특성이 "
            "단순 소비 트렌드가 아니라 주거환경 변화와 상권 흐름이 결합된 형태임을 시사합니다."
        )
        strategy = (
            f"{region_name}에서는 상위 제품군({top_categories}) 중심 포트폴리오를 유지하되, "
            "핵심 연령대에 맞춘 메시지/채널을 분리 운영하는 전략이 유효합니다. "
            "신규 입주·이사 타이밍과 상권 회복 신호가 겹치는 구간에 집중 캠페인을 배치해 전환율을 높일 필요가 있습니다."
        )
        growth = (
            f"기간 내 매출 합계는 {sales_total:,.0f}, 거래 건수는 {tx_count}건이며 뉴스 근거는 {len(news)}건입니다. "
            f"특히 주거개발({housing_dev_count}건)과 지역경제({regional_economy_count}건) 이슈가 동반될 때 "
            "지역 특화 SKU와 패키지 수요가 확대될 가능성이 큽니다. "
            f"{region_name}은 향후 상권 재편 시점에 맞춘 선제적 상품/채널 배치로 성장 여력을 확보할 수 있습니다."
        )
        if len(news) < max(min_evidence_count, 1):
            growth += " 다만 뉴스 근거가 충분하지 않아 추가 수집 후 재평가가 필요합니다."
        future_plan = (
            "단기: 월별 뉴스 수집 자동화, 핵심 연령대 타겟 캠페인, 상위 제품군 재고 최적화. "
            "중기: 주거개발/상권 변화 신호를 반영한 분기별 상품 포트폴리오 조정과 채널 믹스 재설계."
        )

    citations = {
        "overview": evidence_links[:2],
        "characteristics": evidence_links[:3],
        "strategy": evidence_links[:3],
        "growth": evidence_links[:3],
        "future_plan": evidence_links[:2],
    }

    return overview, characteristics, strategy, growth, future_plan, evidence_ids, evidence_summary, citations
