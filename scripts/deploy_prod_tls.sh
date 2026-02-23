#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

if [[ ! -f .env.prod ]]; then
  cp .env.prod.example .env.prod
  echo "[안내] .env.prod를 생성했습니다. 값 입력 후 다시 실행하세요." >&2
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

if grep -Eq '^POSTGRES_PASSWORD=CHANGE_ME$' .env.prod; then
  echo "[오류] .env.prod의 POSTGRES_PASSWORD를 변경해야 합니다." >&2
  exit 1
fi

if grep -Eq '^DATABASE_URL=.*CHANGE_ME.*$' .env.prod; then
  echo "[오류] .env.prod의 DATABASE_URL에 CHANGE_ME가 남아 있습니다." >&2
  exit 1
fi

if ! grep -Eq '^APP_DOMAIN=.+' .env.prod; then
  echo "[오류] .env.prod에 APP_DOMAIN이 필요합니다." >&2
  exit 1
fi

if ! grep -Eq '^ACME_EMAIL=.+' .env.prod; then
  echo "[오류] .env.prod에 ACME_EMAIL이 필요합니다." >&2
  exit 1
fi

compose() {
  if [[ "$COMPOSE" == "docker compose" ]]; then
    BACKEND_BIND_IP=127.0.0.1 FRONTEND_BIND_IP=127.0.0.1 docker compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.prod.tls.yml "$@"
  else
    BACKEND_BIND_IP=127.0.0.1 FRONTEND_BIND_IP=127.0.0.1 docker-compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.prod.tls.yml "$@"
  fi
}

echo "[1/4] 프로덕션(TLS) 이미지 빌드"
compose build

echo "[2/4] 프로덕션(TLS) 서비스 기동"
compose up -d

echo "[3/4] 상태 확인"
compose ps

echo "[4/4] TLS 헬스체크"
"$ROOT_DIR/scripts/healthcheck_prod_tls.sh"

echo "[완료] TLS 배포 절차가 완료되었습니다."
