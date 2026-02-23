from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.models import Region, RegionDemographics
from app.schemas import RegionOut, DemographicsOut
from app.services.seed import REGIONS, DEMOGRAPHICS
from app.utils.date_window import clamp_two_year_window

router = APIRouter(prefix="/regions", tags=["regions"])

FALLBACK_REGIONS = [
    RegionOut(code=code, name_ko=name, sido_code=sido_code)
    for code, name, sido_code in REGIONS
]
FALLBACK_DEMOGRAPHICS = DEMOGRAPHICS
REGION_ORDER = ["seoul", "gyeonggi", "incheon", "busan", "daegu", "ulsan", "daejeon", "gwangju"]
REGION_ORDER_RANK = {code: idx for idx, code in enumerate(REGION_ORDER)}


@router.get("", response_model=list[RegionOut])
def list_regions(db: Session = Depends(get_db)):
    rows = db.query(Region).all()
    if not rows:
        return FALLBACK_REGIONS
    return sorted(rows, key=lambda row: REGION_ORDER_RANK.get(row.code, 999))


@router.get("/{region_code}/demographics", response_model=DemographicsOut)
def get_demographics(region_code: str, as_of: date | None = Query(default=None), db: Session = Depends(get_db)):
    query = db.query(RegionDemographics).filter(RegionDemographics.region_code == region_code)
    if as_of:
        query = query.filter(RegionDemographics.as_of <= as_of)
    row = query.order_by(RegionDemographics.as_of.desc()).first()
    if row:
        return row
    fallback = FALLBACK_DEMOGRAPHICS.get(region_code)
    if not fallback:
        raise HTTPException(status_code=404, detail="Region not found")
    target_date = as_of or date.today()
    return DemographicsOut(
        region_code=region_code,
        population=fallback[0],
        households=fallback[1],
        age_0_19=fallback[2],
        age_20_39=fallback[3],
        age_40_59=fallback[4],
        age_60_plus=fallback[5],
        as_of=target_date,
    )


@router.get("/{region_code}/demographics/history", response_model=list[DemographicsOut])
def get_demographics_history(
    region_code: str,
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    db: Session = Depends(get_db),
):
    from_date, to_date = clamp_two_year_window(from_date, to_date)
    rows = (
        db.query(RegionDemographics)
        .filter(
            RegionDemographics.region_code == region_code,
            RegionDemographics.as_of >= from_date,
            RegionDemographics.as_of <= to_date,
        )
        .order_by(RegionDemographics.as_of.asc())
        .all()
    )
    return rows
