# Production Runbook

## 1) 배포
1. `.env.prod` 준비 (`cp .env.prod.example .env.prod` 후 값 입력)
2. `POSTGRES_PASSWORD`, `DATABASE_URL`의 `CHANGE_ME` 제거
3. `./scripts/deploy_prod.sh`
4. `./scripts/healthcheck_prod.sh`

## 1-1) 도메인/TLS 배포 (Caddy)
1. DNS A 레코드를 운영 서버 공인 IP로 연결
2. 방화벽에서 `80/tcp`, `443/tcp` 허용
3. `.env.prod`에 `APP_DOMAIN`, `ACME_EMAIL` 입력
4. `./scripts/deploy_prod_tls.sh`
5. `./scripts/healthcheck_prod_tls.sh`

참고:
- `nip.io`는 공용 도메인 발급량 제한으로 ACME(Let's Encrypt) 발급이 막힐 수 있습니다.
- `sslip.io` 또는 자체 보유 도메인 사용을 권장합니다.
- 점검 호스트의 DNS/네트워크 제약으로 외부 HTTPS 확인이 불가할 때는
  `TLS_SKIP_EXTERNAL_CHECK=true ./scripts/healthcheck_prod_tls.sh`로 내부 검증만 수행할 수 있습니다.

## 2) 롤백
1. 직전 이미지 태그로 `docker-compose.prod.yml`의 image를 교체
2. `docker compose -f docker-compose.prod.yml up -d`
3. `./scripts/healthcheck_prod.sh`

## 3) 장애 대응
- backend 비정상: `docker compose -f docker-compose.prod.yml logs -f backend`
- db 비정상: `docker compose -f docker-compose.prod.yml logs -f db`
- 뉴스 수집 0건:
  - `NEWS_PROVIDER=google_rss` 기본값 확인
  - `NEWS_PROVIDER=naver` 사용 시 `.env.prod`의 `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET` 확인
- TLS 인증서/리버스프록시 이슈: `docker-compose --env-file .env.prod -f docker-compose.prod.yml -f docker-compose.prod.tls.yml logs -f caddy`

## 4) 백업/복구
- 백업: `./scripts/backup_db.sh`
- 복구: `./scripts/restore_db.sh backups/<FILE>.sql.gz`

## 5) 운영 체크
- backend health: `/health`
- frontend 응답: `http://<HOST>:3000`
- API 문서: `http://<HOST>:8000/docs`
- TLS 진입점: `https://<APP_DOMAIN>`
- TLS API health: `https://<APP_DOMAIN>/api/health`
- 지역 드롭다운 fallback: `/regions` API가 실패/빈 응답이어도 화면에서 7개 지역(서울/인천/경기/대전/대구/부산/광주) 선택 가능해야 함
