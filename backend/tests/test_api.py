from datetime import date, timedelta

from app.api.regions import get_demographics, list_regions



def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_regions_and_demographics(client):
    regions = client.get("/regions")
    assert regions.status_code == 200
    data = regions.json()
    assert len(data) >= 7
    assert "sido_code" in data[0]

    code = data[0]["code"]
    dem = client.get(f"/regions/{code}/demographics")
    assert dem.status_code == 200
    assert dem.json()["region_code"] == code


def test_sales_summary(client):
    today = date.today()
    start = (today - timedelta(days=30)).isoformat()
    end = today.isoformat()
    res = client.get(f"/sales/summary?region_code=seoul&from={start}&to={end}")
    assert res.status_code == 200
    payload = res.json()
    assert payload["region_code"] == "seoul"


def test_generate_report(client):
    today = date.today()
    payload = {
        "region_code": "seoul",
        "period_from": (today - timedelta(days=30)).isoformat(),
        "period_to": today.isoformat(),
    }
    res = client.post("/reports/generate", json=payload)
    assert res.status_code == 200
    report = res.json()
    assert report["report_version"] == "v2"
    assert "overview_text" in report
    assert "characteristics_text" in report
    assert "citations" in report
    assert "generation_inputs_hash" in report
    assert "evidence_summary" in report
    report_id = report["id"]
    get_res = client.get(f"/reports/{report_id}")
    assert get_res.status_code == 200


def test_sync_news_endpoint_smoke(client):
    today = date.today()
    start = (today - timedelta(days=3)).isoformat()
    end = today.isoformat()
    res = client.post(f"/news/collect?from={start}&to={end}&region_code=seoul")
    assert res.status_code == 200
    payload = res.json()
    assert "inserted" in payload
    assert "scanned" in payload
    assert "filtered_out" in payload
    assert "duplicate_skipped" in payload
    assert "quality_rejected" in payload
    assert "window_from" in payload
    assert "window_to" in payload
    assert "by_source" in payload
    assert "quality_thresholds" in payload


def test_sales_upload_partial_success(client):
    csv_data = (
        "region,year,quarter,sales,product_category,store_count\n"
        "서울,2026,1,100000,책상,3\n"
        "seoul,2026,2,-5,의자,4\n"
        "busan,bad,1,200000,책상,5\n"
        "invalid,2026,3,300000,소파,2\n"
    )
    files = {"file": ("sales.csv", csv_data, "text/csv")}
    res = client.post("/sales/upload", files=files)
    assert res.status_code == 200
    payload = res.json()
    assert payload["uploaded"] == 1
    assert payload["rejected"] == 3
    assert len(payload["errors"]) == 3


def test_sales_dimension_summary(client):
    today = date.today()
    start = (today - timedelta(days=1825)).isoformat()  # 5년
    end = today.isoformat()
    res = client.get(f"/sales/summary/dimensions?region_code=seoul&from={start}&to={end}")
    assert res.status_code == 200
    payload = res.json()
    assert payload["region_code"] == "seoul"
    assert "by_year" in payload
    assert "by_product_category" in payload


def test_regions_fallback_when_db_empty():
    class EmptyQuery:
        def order_by(self, *_args, **_kwargs):
            return self

        def all(self):
            return []

    class EmptyDB:
        def query(self, *_args, **_kwargs):
            return EmptyQuery()

    regions = list_regions(db=EmptyDB())
    assert len(regions) == 7
    assert [r.name_ko for r in regions] == ["서울", "인천", "경기", "대전", "대구", "부산", "광주"]


def test_demographics_fallback_when_db_empty():
    class EmptyQuery:
        def filter(self, *_args, **_kwargs):
            return self

        def order_by(self, *_args, **_kwargs):
            return self

        def first(self):
            return None

    class EmptyDB:
        def query(self, *_args, **_kwargs):
            return EmptyQuery()

    row = get_demographics("seoul", as_of=None, db=EmptyDB())
    assert row.region_code == "seoul"
    assert row.population > 0
    assert row.households > 0
