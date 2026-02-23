#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

if ! command -v docker-compose >/dev/null 2>&1; then
  echo "[오류] docker-compose 명령이 필요합니다." >&2
  exit 1
fi

compose() {
  docker-compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.tunnel.yml "$@"
}

echo "[1/3] 서비스 기동"
compose up -d db backend frontend tunnel

echo "[2/3] 터널 URL 확인"
URL=""
for i in {1..30}; do
  URL="$(compose logs --tail=60 tunnel | grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' | tail -n 1 || true)"
  if [[ -n "$URL" ]]; then
    break
  fi
  sleep 2
done

if [[ -z "$URL" ]]; then
  echo "[오류] trycloudflare URL을 확인하지 못했습니다." >&2
  compose logs --tail=120 tunnel >&2 || true
  exit 1
fi

echo "[3/3] 완료"
echo "무료 임시 URL: $URL"
