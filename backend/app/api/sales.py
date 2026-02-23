import csv
import hashlib
import io
from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import DeskerSale, Region, SalesUploadBatch, SalesUploadError
from app.schemas import SalesDimensionSummaryOut, SalesSeriesPointOut, SalesSummaryOut, SalesUploadOut
from app.utils.date_window import clamp_two_year_window

router = APIRouter(tags=["sales"])


REGION_ALIASES = {
    "서울": "seoul",
    "서울특별시": "seoul",
    "인천": "incheon",
    "인천광역시": "incheon",
    "경기": "gyeonggi",
    "경기도": "gyeonggi",
    "대전": "daejeon",
    "대전광역시": "daejeon",
    "대구": "daegu",
    "대구광역시": "daegu",
    "부산": "busan",
    "부산광역시": "busan",
    "광주": "gwangju",
    "광주광역시": "gwangju",
}


def _normalize_region(raw_region: str) -> str:
    raw = (raw_region or "").strip()
    if not raw:
        return ""
    lowered = raw.lower()
    return REGION_ALIASES.get(raw, REGION_ALIASES.get(lowered, lowered))


@router.post("/sales/upload", response_model=SalesUploadOut)
def upload_sales_csv(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="CSV only")

    content = file.file.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    headers = {h.strip() for h in (reader.fieldnames or [])}

    new_required = {"region", "year", "sales", "product_category"}
    old_required = {"sales_amount", "date", "region"}
    is_new_schema = new_required.issubset(headers)
    is_old_schema = old_required.issubset(headers)

    if not is_new_schema and not is_old_schema:
        raise HTTPException(
            status_code=400,
            detail="CSV columns must include either region,year,sales,product_category(+,quarter,store_count) or sales_amount,date,region",
        )

    region_codes = {r.code for r in db.query(Region).all()}
    batch_seed = f"{file.filename}:{uuid4().hex}:{hashlib.sha256(content.encode()).hexdigest()}"
    batch_id = hashlib.sha256(batch_seed.encode()).hexdigest()
    errors = []
    rows = []

    for line_no, row in enumerate(reader, start=2):
        normalized_region = _normalize_region((row.get("region") or ""))
        if not normalized_region:
            errors.append(
                {
                    "row_number": line_no,
                    "column": "region",
                    "reason": "missing_required",
                    "raw_value": row.get("region"),
                }
            )
            continue
        if normalized_region not in region_codes:
            errors.append(
                {
                    "row_number": line_no,
                    "column": "region",
                    "reason": "unknown_region",
                    "raw_value": row.get("region"),
                }
            )
            continue

        if is_new_schema:
            raw_year = (row.get("year") or "").strip()
            raw_sales = (row.get("sales") or "").strip()
            raw_category = (row.get("product_category") or "").strip()
            raw_quarter = (row.get("quarter") or "").strip()
            raw_store_count = (row.get("store_count") or "").strip()

            try:
                year = int(raw_year)
                if year < 2000 or year > 2100:
                    raise ValueError
            except ValueError:
                errors.append(
                    {
                        "row_number": line_no,
                        "column": "year",
                        "reason": "invalid_year",
                        "raw_value": raw_year,
                    }
                )
                continue

            try:
                sales = float(raw_sales)
                if sales < 0:
                    raise ValueError
            except ValueError:
                errors.append(
                    {
                        "row_number": line_no,
                        "column": "sales",
                        "reason": "invalid_number",
                        "raw_value": raw_sales,
                    }
                )
                continue

            if not raw_category:
                errors.append(
                    {
                        "row_number": line_no,
                        "column": "product_category",
                        "reason": "missing_required",
                        "raw_value": row.get("product_category"),
                    }
                )
                continue

            quarter = None
            if raw_quarter:
                try:
                    quarter = int(raw_quarter)
                    if quarter not in {1, 2, 3, 4}:
                        raise ValueError
                except ValueError:
                    errors.append(
                        {
                            "row_number": line_no,
                            "column": "quarter",
                            "reason": "invalid_quarter",
                            "raw_value": raw_quarter,
                        }
                    )
                    continue

            store_count = None
            if raw_store_count:
                try:
                    store_count = int(raw_store_count)
                    if store_count < 0:
                        raise ValueError
                except ValueError:
                    errors.append(
                        {
                            "row_number": line_no,
                            "column": "store_count",
                            "reason": "invalid_number",
                            "raw_value": raw_store_count,
                        }
                    )
                    continue

            month = 1 if quarter is None else (quarter - 1) * 3 + 1
            sales_date = date(year, month, 1)
            rows.append((normalized_region, sales_date, sales, year, quarter, raw_category, store_count))
        else:
            raw_amount = (row.get("sales_amount") or "").strip()
            raw_date = (row.get("date") or "").strip()

            try:
                amount = float(raw_amount)
                if amount < 0:
                    raise ValueError
            except ValueError:
                errors.append(
                    {
                        "row_number": line_no,
                        "column": "sales_amount",
                        "reason": "invalid_number",
                        "raw_value": raw_amount,
                    }
                )
                continue

            try:
                sales_date = date.fromisoformat(raw_date)
            except ValueError:
                errors.append(
                    {
                        "row_number": line_no,
                        "column": "date",
                        "reason": "invalid_date",
                        "raw_value": raw_date,
                    }
                )
                continue

            rows.append((normalized_region, sales_date, amount, sales_date.year, None, "unknown", None))

    db.add(
        SalesUploadBatch(
            id=batch_id,
            filename=file.filename or "upload.csv",
            total_rows=len(rows) + len(errors),
            valid_rows=len(rows),
            invalid_rows=len(errors),
        )
    )

    for region_code, sales_date, amount, year, quarter, product_category, store_count in rows:
        db.add(
            DeskerSale(
                region_code=region_code,
                sales_date=sales_date,
                sales_amount=amount,
                year=year,
                quarter=quarter,
                product_category=product_category,
                store_count=store_count,
                upload_batch_id=batch_id,
            )
        )
    for err in errors:
        db.add(
            SalesUploadError(
                batch_id=batch_id,
                row_number=err["row_number"],
                column_name=err["column"],
                reason_code=err["reason"],
                reason_detail=err["reason"],
                raw_value=err.get("raw_value"),
            )
        )
    db.commit()

    return {
        "uploaded": len(rows),
        "rejected": len(errors),
        "errors": errors,
        "batch_id": batch_id,
    }


@router.get("/sales/summary", response_model=SalesSummaryOut)
def sales_summary(
    region_code: str,
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    db: Session = Depends(get_db),
):
    from_date, to_date = clamp_two_year_window(from_date, to_date)
    total_sales, tx_count = (
        db.query(func.coalesce(func.sum(DeskerSale.sales_amount), 0.0), func.count(DeskerSale.id))
        .filter(
            DeskerSale.region_code == region_code,
            DeskerSale.sales_date >= from_date,
            DeskerSale.sales_date <= to_date,
        )
        .one()
    )
    return SalesSummaryOut(
        region_code=region_code,
        total_sales=float(total_sales),
        tx_count=tx_count,
        period_from=from_date,
        period_to=to_date,
    )


@router.get("/sales/summary/dimensions", response_model=SalesDimensionSummaryOut)
def sales_dimension_summary(
    region_code: str,
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    db: Session = Depends(get_db),
):
    from_date, to_date = clamp_two_year_window(from_date, to_date)

    by_year_rows = (
        db.query(
            DeskerSale.year,
            func.coalesce(func.sum(DeskerSale.sales_amount), 0.0),
            func.count(DeskerSale.id),
        )
        .filter(
            DeskerSale.region_code == region_code,
            DeskerSale.sales_date >= from_date,
            DeskerSale.sales_date <= to_date,
        )
        .group_by(DeskerSale.year)
        .order_by(DeskerSale.year.asc())
        .all()
    )

    by_category_rows = (
        db.query(
            DeskerSale.product_category,
            func.coalesce(func.sum(DeskerSale.sales_amount), 0.0),
            func.count(DeskerSale.id),
        )
        .filter(
            DeskerSale.region_code == region_code,
            DeskerSale.sales_date >= from_date,
            DeskerSale.sales_date <= to_date,
        )
        .group_by(DeskerSale.product_category)
        .order_by(func.sum(DeskerSale.sales_amount).desc())
        .all()
    )

    return SalesDimensionSummaryOut(
        region_code=region_code,
        by_year=[
            SalesSeriesPointOut(key=str(year), sales=float(total), tx_count=count)
            for year, total, count in by_year_rows
            if year
        ],
        by_product_category=[
            SalesSeriesPointOut(key=category or "unknown", sales=float(total), tx_count=count)
            for category, total, count in by_category_rows
        ],
    )
