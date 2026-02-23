# Operational Readiness Report

## 검증 일시
- 2026-02-20

## 완료 항목
1. 프로덕션 이미지 빌드
- `backend/Dockerfile`
- `frontend/Dockerfile`

2. 프로덕션 배포
- `./scripts/deploy_prod.sh` 성공
- `db/backend/frontend` 모두 정상 기동
- `backend /health` 200
- `frontend` HTTP 200

3. 운영 스크립트
- `./scripts/healthcheck_prod.sh` 성공
- `./scripts/backup_db.sh` 성공
  - 생성 파일: `backups/20260220_122937.sql.gz`

4. 앱 수명주기 개선
- FastAPI `@app.on_event` 제거
- `lifespan` 기반 startup/shutdown 적용
- 뉴스 수집 루프 stop signal 지원

5. 운영 보안/신뢰성 보강
- backend/frontend 컨테이너 non-root 사용자 실행
- frontend Next.js standalone 이미지로 경량화
- 배포/백업/복구 스크립트 `.env.prod` `source` 제거 및 `--env-file` 적용
- 배포 스크립트에 `CHANGE_ME`/`DATABASE_URL` 검증 추가
- frontend healthcheck 안정화(컨테이너 IP 자동 탐지)

6. 운영 도메인/TLS 경로 추가
- `docker-compose.prod.tls.yml` 추가(Caddy reverse proxy)
- `infra/caddy/Caddyfile` 추가(HTTPS 자동 인증서 + `/api/*` 백엔드 라우팅)
- `scripts/deploy_prod_tls.sh`, `scripts/healthcheck_prod_tls.sh` 추가

## 확인된 주의사항
1. `.env.prod`의 DB 비밀번호와 기존 DB 볼륨 비밀번호가 다르면 backend 기동 실패
- 해결: 비밀번호 일치 또는 볼륨 재초기화

2. 프로덕션 이미지에는 테스트 코드(`backend/tests`)를 포함하지 않음
- 의도된 설정(운영 이미지 경량화)
- 테스트는 dev 경로에서 수행

## 판정
- 운영 서비스 배포 최소 필수 기준 충족
