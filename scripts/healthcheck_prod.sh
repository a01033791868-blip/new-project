#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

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

ENV_FILE_ARGS=()
if [[ -f .env.prod ]]; then
  ENV_FILE_ARGS=(--env-file .env.prod)
fi

compose() {
  if [[ "$COMPOSE" == "docker compose" ]]; then
    docker compose "${ENV_FILE_ARGS[@]}" -f docker-compose.prod.yml "$@"
  else
    docker-compose "${ENV_FILE_ARGS[@]}" -f docker-compose.prod.yml "$@"
  fi
}

compose ps

echo "[체크] backend /health"
for i in {1..20}; do
  if compose exec -T backend python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health', timeout=3).read().decode())"; then
    break
  fi
  if [[ "$i" -eq 20 ]]; then
    echo "[오류] backend /health 확인 실패" >&2
    exit 1
  fi
  sleep 2
done

echo "[체크] frontend HTTP"
for i in {1..20}; do
  if compose exec -T frontend node -e "const os=require('os');const ip=Object.values(os.networkInterfaces()).flat().find(v=>v&&v.family==='IPv4'&&!v.internal)?.address||'127.0.0.1';fetch(\`http://\${ip}:3000\`).then(r=>{console.log('status',r.status); process.exit(r.ok?0:1)}).catch(()=>process.exit(1))"; then
    break
  fi
  if [[ "$i" -eq 20 ]]; then
    echo "[오류] frontend HTTP 확인 실패" >&2
    exit 1
  fi
  sleep 2
done

echo "[완료] 프로덕션 헬스체크 통과"
