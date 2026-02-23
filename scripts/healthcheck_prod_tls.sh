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

APP_DOMAIN="$(grep '^APP_DOMAIN=' .env.prod | head -n 1 | cut -d= -f2-)"
if [[ -z "${APP_DOMAIN}" ]]; then
  echo "[오류] .env.prod에 APP_DOMAIN이 필요합니다." >&2
  exit 1
fi

# For IP-based wildcard domains (e.g., x.x.x.x.sslip.io), DNS may be flaky on some hosts.
# Derive a deterministic resolve target so local TLS validation can proceed.
TLS_CHECK_RESOLVE_IP="${TLS_CHECK_RESOLVE_IP:-}"
if [[ -z "${TLS_CHECK_RESOLVE_IP}" ]]; then
  maybe_ip="$(echo "${APP_DOMAIN}" | awk -F'.' '{if (NF >= 5) print $1"."$2"."$3"."$4; else print ""}')"
  if [[ "${maybe_ip}" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
    TLS_CHECK_RESOLVE_IP="${maybe_ip}"
  fi
fi

compose() {
  if [[ "$COMPOSE" == "docker compose" ]]; then
    BACKEND_BIND_IP=127.0.0.1 FRONTEND_BIND_IP=127.0.0.1 docker compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.prod.tls.yml "$@"
  else
    BACKEND_BIND_IP=127.0.0.1 FRONTEND_BIND_IP=127.0.0.1 docker-compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.prod.tls.yml "$@"
  fi
}

curl_tls() {
  local url="$1"
  if [[ -n "${TLS_CHECK_RESOLVE_IP}" ]]; then
    curl -fsS --max-time 10 --resolve "${APP_DOMAIN}:443:${TLS_CHECK_RESOLVE_IP}" "${url}"
  else
    curl -fsS --max-time 10 "${url}"
  fi
}

compose ps

echo "[체크] 내부 서비스"
"$ROOT_DIR/scripts/healthcheck_prod.sh"

echo "[체크] 외부 HTTPS"
if [[ "${TLS_SKIP_EXTERNAL_CHECK:-false}" == "true" ]]; then
  echo "[스킵] TLS_SKIP_EXTERNAL_CHECK=true 이므로 외부 HTTPS/API 검증을 건너뜁니다."
else
  for i in {1..20}; do
    if curl_tls "https://${APP_DOMAIN}" >/dev/null; then
      break
    fi
    if [[ "$i" -eq 20 ]]; then
      echo "[오류] https://${APP_DOMAIN} 확인 실패" >&2
      exit 1
    fi
    sleep 3
  done

  echo "[체크] 외부 API"
  for i in {1..20}; do
    if curl_tls "https://${APP_DOMAIN}/api/health" | grep -q '"status":"ok"'; then
      break
    fi
    if [[ "$i" -eq 20 ]]; then
      echo "[오류] https://${APP_DOMAIN}/api/health 확인 실패" >&2
      exit 1
    fi
    sleep 3
  done
fi

echo "[완료] TLS 헬스체크 통과"
