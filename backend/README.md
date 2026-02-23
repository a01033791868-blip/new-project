# Backend

## Run

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Production image run command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Optional env for news collection:

```bash
export NEWS_PROVIDER=serpapi
# NEWS_PROVIDER=serpapi 인 경우 필요
# export SERPAPI_KEY=...
# NEWS_PROVIDER=google_cse 인 경우 필요
# export GOOGLE_API_KEY=...
# export GOOGLE_CSE_ID=...
# NEWS_PROVIDER=naver 인 경우에만 필요
# export NAVER_CLIENT_ID=...
# export NAVER_CLIENT_SECRET=...
export NEWSAPI_KEY=...
export OPENAI_API_KEY=...
export NEWS_SYNC_ON_STARTUP=false
export NEWS_SYNC_ENABLED=false
export NEWS_MIN_QUALITY_SCORE=0.55
export NEWS_REGION_MATCH_MIN_SCORE=0.30
export NEWS_TOPIC_MATCH_MIN_SCORE=0.20
export NEWS_EXCLUDE_PATTERNS=\"광고,이벤트,협찬,프로모션,체험단\"
```

## Test

```bash
docker compose run --rm backend sh -lc 'export PYTEST_DATABASE_URL=${PYTEST_DATABASE_URL:-sqlite:////tmp/furniture_test.db}; pip install -r requirements.txt && PYTHONPATH=/app pytest -q'
```

프로젝트 루트에서 전체 검증 자동 실행:

```bash
./scripts/validate_docker_mvp.sh
```

## Troubleshooting

```bash
docker compose logs -f backend
docker compose logs -f db
```

- `No module named ...`: 컨테이너 재생성(`docker compose up --build`)
- DB 연결 실패: `db` healthcheck 완료 여부 확인(`docker compose ps`)

## Production
- 배포: `./scripts/deploy_prod.sh`
- 헬스체크: `./scripts/healthcheck_prod.sh`
- 백업: `./scripts/backup_db.sh`
- 복구: `./scripts/restore_db.sh backups/<FILE>.sql.gz`
