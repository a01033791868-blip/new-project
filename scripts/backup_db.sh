#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f .env.prod ]]; then
  echo "[오류] .env.prod 파일이 필요합니다." >&2
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "[오류] docker 명령이 필요합니다." >&2
  exit 1
fi

COMPOSE=""
if docker compose version >/dev/null 2>&1; then
  COMPOSE="docker compose"
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE="docker-compose"
else
  echo "[오류] docker compose 또는 docker-compose가 필요합니다." >&2
  exit 1
fi

mkdir -p backups
TS="$(date +%Y%m%d_%H%M%S)"
OUT="backups/${TS}.sql.gz"

compose() {
  if [[ "$COMPOSE" == "docker compose" ]]; then
    docker compose --env-file .env.prod -f docker-compose.prod.yml "$@"
  else
    docker-compose --env-file .env.prod -f docker-compose.prod.yml "$@"
  fi
}

compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$OUT"

echo "[완료] 백업 파일 생성: $OUT"
