#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "[오류] '$1' 명령을 찾을 수 없습니다. 설치 후 다시 실행하세요." >&2
    exit 1
  fi
}

require_cmd docker
require_cmd curl

COMPOSE_CMD=""
if docker compose version >/dev/null 2>&1; then
  COMPOSE_CMD="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE_CMD="docker-compose"
else
  echo "[오류] docker compose 또는 docker-compose 를 사용할 수 없습니다." >&2
  exit 1
fi

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "[안내] .env 파일을 .env.example 기반으로 생성했습니다."
fi

echo "[1/9] Docker 서비스 기동"
$COMPOSE_CMD up --build -d

echo "[2/9] 서비스 상태 확인"
$COMPOSE_CMD ps

echo "[3/9] 백엔드 로그 샘플 확인"
$COMPOSE_CMD logs --tail=80 backend || true

echo "[4/9] 백엔드 헬스체크 대기"
for i in $(seq 1 30); do
  if curl -fsS "http://localhost:8000/health" >/dev/null; then
    echo "[OK] backend is healthy"
    break
  fi
  sleep 2
  if [[ "$i" -eq 30 ]]; then
    echo "[오류] 백엔드 헬스체크 실패" >&2
    exit 1
  fi
done

echo "[5/9] 테스트 스키마 준비"
$COMPOSE_CMD run --rm backend sh -lc 'export PYTEST_DATABASE_URL=${PYTEST_DATABASE_URL:-sqlite:////tmp/furniture_test.db}; export DATABASE_URL=$PYTEST_DATABASE_URL; pip install -r requirements.txt && PYTHONPATH=/app python -c "from app.main import initialize_database; initialize_database(); print(\"schema_ready\")"'

echo "[6/9] 백엔드 테스트 실행"
$COMPOSE_CMD run --rm backend sh -lc 'export PYTEST_DATABASE_URL=${PYTEST_DATABASE_URL:-sqlite:////tmp/furniture_test.db}; pip install -r requirements.txt && PYTHONPATH=/app pytest -q'

echo "[7/9] 뉴스 수집 API 검증 (/news/collect)"
DATE_RANGE="$(python3 - <<'PY'
from datetime import date, timedelta
end = date.today()
start = end - timedelta(days=30)
print(start.isoformat(), end.isoformat())
PY
)"
FROM_DATE="$(echo "$DATE_RANGE" | awk '{print $1}')"
TO_DATE="$(echo "$DATE_RANGE" | awk '{print $2}')"
curl -fsS -X POST "http://localhost:8000/news/collect?from=${FROM_DATE}&to=${TO_DATE}&region_code=seoul" >/tmp/news_collect.json
echo "[OK] /news/collect 호출 성공"

echo "[8/9] CSV 업로드 및 집계 API 검증"
curl -fsS -X POST "http://localhost:8000/sales/upload" -F "file=@sample_sales.csv" >/tmp/sales_upload.json
curl -fsS "http://localhost:8000/sales/summary?region_code=seoul&from=${FROM_DATE}&to=${TO_DATE}" >/tmp/sales_summary.json
curl -fsS "http://localhost:8000/sales/summary/dimensions?region_code=seoul&from=${FROM_DATE}&to=${TO_DATE}" >/tmp/sales_dimensions.json
echo "[OK] /sales/upload, /sales/summary, /sales/summary/dimensions 호출 성공"

echo "[9/9] 보고서 생성 API 검증"
curl -fsS -X POST "http://localhost:8000/reports/generate" \
  -H "Content-Type: application/json" \
  -d "{\"region_code\":\"seoul\",\"period_from\":\"${FROM_DATE}\",\"period_to\":\"${TO_DATE}\",\"report_template_version\":\"v2\",\"min_evidence_count\":3}" \
  >/tmp/report_generate.json
echo "[OK] /reports/generate 호출 성공"

echo "[추가] 권장 수동 검증"
echo "- 브라우저: http://localhost:3000"
echo "- API 문서: http://localhost:8000/docs"
echo "- 뉴스 수집: POST /news/collect"

echo "[완료] Docker MVP 검증 절차가 끝났습니다."
