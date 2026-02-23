# Furniture Market Dashboard MVP

`kyungtae/plan.1`의 요구사항을 구현한 MVP입니다.

## 포함 기능
- 7개 지역 드롭다운 선택 (API 실패/빈 응답 시에도 고정 7개 fallback 보장)
- 시도코드(행정구역 코드) 함께 제공
- 지역 기본 통계(인구/세대/연령비율) 조회
- 최근 5년 윈도우 뉴스 조회
- 데스커 매출 CSV 업로드 및 검증(신규 스키마 지원)
- 지역/기간 기준 매출 요약
- 연도/제품군 기준 매출 집계
- 5개 섹션 AI 보고서 생성 및 근거 링크 제공
- 뉴스 수집 파이프라인(`POST /news/collect`)
- 뉴스 품질 필터링(지역/주제 매칭, 중복 URL 정규화, 품질 점수)
- 뉴스 주제 4종 지원: `living`, `real_estate`, `housing_development`, `regional_economy`

## 빠른 실행 (Docker)

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API docs: http://localhost:8000/docs

상태 확인:

```bash
docker compose ps
docker compose logs -f backend
```

## 수동 실행

### 1) Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2) Frontend

```bash
cd frontend
npm install
NEXT_PUBLIC_API_BASE=http://localhost:8000 npm run dev
```

## CSV 업로드 스키마
- 권장 컬럼: `region,year,quarter,sales,product_category,store_count`
- 하위 호환 컬럼: `sales_amount,date,region`
- 예시 파일: `sample_sales.csv`

## 뉴스 소스 설정
- 권장: `NEWS_PROVIDER=serpapi` (SerpAPI Google News)
- 대안: `NEWS_PROVIDER=google_cse`, `NEWS_PROVIDER=google_rss`, `NEWS_PROVIDER=naver`, `NEWS_PROVIDER=newsapi`
- 지역별 키워드 기반 수집 주제:
  - `living` (가구/리빙/인테리어)
  - `real_estate` (부동산/입주/분양)
  - `housing_development` (부동산 개발/주거단지 조성/재건축)
  - `regional_economy` (지역경제/상권/고용/소비 동향)
- `SERPAPI_KEY=<발급값>`
- `GOOGLE_API_KEY=<발급값>`
- `GOOGLE_CSE_ID=<발급값>`
- `NAVER_CLIENT_ID=<발급값>`
- `NAVER_CLIENT_SECRET=<발급값>`
- `NEWSAPI_KEY=<발급값>`
- `NEWS_MIN_QUALITY_SCORE` (기본: `0.55`)
- `NEWS_REGION_MATCH_MIN_SCORE` (기본: `0.30`)
- `NEWS_TOPIC_MATCH_MIN_SCORE` (기본: `0.20`)
- `NEWS_EXCLUDE_PATTERNS` (기본: `광고,이벤트,협찬,프로모션,체험단`)
- 선택: `OPENAI_API_KEY`, `OPENAI_MODEL` (LLM 보고서 생성)

`.env` 사용 권장:

```bash
cp .env.example .env
```

예시:

```bash
cd backend
export NEWS_PROVIDER=serpapi
# serpapi 사용 시 필요
# export SERPAPI_KEY=...
# google_cse 사용 시 필요
# export GOOGLE_API_KEY=...
# export GOOGLE_CSE_ID=...
# naver 사용 시에만 필요
# export NAVER_CLIENT_ID=...
# export NAVER_CLIENT_SECRET=...
uvicorn app.main:app --reload --port 8000
```

수동 동기화 API:

```bash
curl -X POST "http://localhost:8000/news/collect?from=2026-01-01&to=2026-02-20&region_code=seoul"
```

동기화 응답 예시 필드:
- `inserted`
- `scanned`
- `filtered_out`
- `duplicate_skipped`
- `quality_rejected`

## 테스트

```bash
docker compose run --rm backend sh -lc 'export PYTEST_DATABASE_URL=${PYTEST_DATABASE_URL:-sqlite:////tmp/furniture_test.db}; pip install -r requirements.txt && PYTHONPATH=/app pytest -q'
```

## 운영 배포 (단일 VM + Docker Compose)
1. 운영 환경 파일 생성 및 값 입력

```bash
cp .env.prod.example .env.prod
```

`POSTGRES_PASSWORD`, `DATABASE_URL`의 `CHANGE_ME`를 실제 값으로 변경해야 배포가 진행됩니다.

2. 운영 배포 실행

```bash
./scripts/deploy_prod.sh
```

3. 운영 헬스체크

```bash
./scripts/healthcheck_prod.sh
```

4. 백업/복구

```bash
./scripts/backup_db.sh
./scripts/restore_db.sh backups/<FILE>.sql.gz
```

### 운영 배포 + 도메인/TLS (Caddy)
1. DNS에서 도메인을 서버 IP로 연결하고, `80/443` 포트를 개방합니다.
2. `.env.prod`에 아래 값을 입력합니다.
- `APP_DOMAIN=your.domain.com`
- `ACME_EMAIL=you@example.com`

3. TLS 배포 실행

```bash
./scripts/deploy_prod_tls.sh
```

4. TLS 헬스체크

```bash
./scripts/healthcheck_prod_tls.sh
```

접속 경로:
- 웹: `https://<APP_DOMAIN>`
- API: `https://<APP_DOMAIN>/api`
- API 문서: `https://<APP_DOMAIN>/api/docs`

상세 운영 절차: `RUNBOOK_PROD.md`

검증 자동화 스크립트:

```bash
./scripts/validate_docker_mvp.sh
```

검증 결과 기록 템플릿:
- `VALIDATION_REPORT_TEMPLATE.md`

## 수동 E2E 체크리스트 (MVP)
1. 지역 드롭다운: 초기 진입 시 7개 지역(서울/인천/경기/대전/대구/부산/광주) 노출 확인 (API 실패 시에도 동일)
2. 기본 조회: 대시보드에서 지역 선택 후 인구/세대/연령비율 표시 확인
3. 뉴스 수집: `뉴스 수집` 클릭 후 메시지에 `scanned/inserted/duplicate_skipped/quality_rejected` 표시 확인
4. 매출 업로드: `sample_sales.csv` 업로드 후 매출 요약 반영 확인
5. 보고서 생성: `보고서 생성` 클릭 후 5개 섹션(지역 개요/지역 특성/영업 전략/성장 가능성/향후 계획)과 근거 링크 확인
6. 품질 필터 확인: `GET /regions/{region}/news?...&min_quality_score=0.8` 호출 시 결과 건수 감소 확인

## 장애 대응 런북(1차)
1. 백엔드 기동 실패: `docker compose logs backend`로 DB 연결 오류/의존성 설치 오류 확인
2. 뉴스 수집 0건: `NEWS_PROVIDER` 및 키 설정 확인(`serpapi` 권장, `SERPAPI_KEY` 필요). `naver` 선택 시 `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET` 값 확인
3. 뉴스가 과도하게 적음: `NEWS_MIN_QUALITY_SCORE`를 일시적으로 `0.45`로 낮춰 재확인
4. DB 초기화 필요: `docker compose down -v` 후 `docker compose up --build` 재기동

## GitHub + Vercel 배포
- 프론트(Vercel) + 백엔드(별도 호스팅) 배포 절차는 `DEPLOY_GITHUB_VERCEL.md` 참고
- 핵심:
  - Vercel Root Directory: `frontend`
  - Vercel Env: `NEXT_PUBLIC_API_BASE=https://<your-backend-domain>`
  - Backend CORS: `CORS_ORIGINS=https://<your-vercel-domain>`
