#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "사용법: $0 <backup.sql.gz>" >&2
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

BACKUP_FILE="$1"
if [[ ! -f "$BACKUP_FILE" ]]; then
  echo "[오류] 백업 파일을 찾을 수 없습니다: $BACKUP_FILE" >&2
  exit 1
fi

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

read -r -p "정말 복구를 진행할까요? 기존 데이터가 덮어써질 수 있습니다. (yes/no): " ANSWER
if [[ "$ANSWER" != "yes" ]]; then
  echo "[중단] 복구를 취소했습니다."
  exit 0
fi

compose() {
  if [[ "$COMPOSE" == "docker compose" ]]; then
    docker compose --env-file .env.prod -f docker-compose.prod.yml "$@"
  else
    docker-compose --env-file .env.prod -f docker-compose.prod.yml "$@"
  fi
}

gunzip -c "$BACKUP_FILE" | compose exec -T db sh -lc 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'

echo "[완료] 복구가 끝났습니다."
