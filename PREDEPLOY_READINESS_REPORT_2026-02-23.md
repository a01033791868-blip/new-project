# Pre-Deploy Readiness Report

## 점검 일시
- 2026-02-23 (KST)

## 범위
- plan.2 기능 구현 이후, 실제 운영 배포 직전 단계의 안정화/검증
- 외부 HTTPS 검증은 운영 네트워크 조건(DNS/방화벽/공인망)에서 최종 수행 대상으로 분리

## 실행 결과 요약
1. 로컬 개발 통합 검증
- `./scripts/validate_docker_mvp.sh` 실행
- 결과: 백엔드 테스트 `10 passed`
- API 스모크 통과:
  - `POST /news/collect`
  - `POST /sales/upload`
  - `GET /sales/summary`
  - `GET /sales/summary/dimensions`
  - `POST /reports/generate`

2. 프로덕션(비TLS) 리허설
- `./scripts/deploy_prod.sh` 실행 성공
- `./scripts/healthcheck_prod.sh` 실행 성공
- 내부 상태:
  - backend health: `{"status":"ok"}`
  - frontend health: HTTP 200

3. 프로덕션(TLS) 리허설
- `TLS_SKIP_EXTERNAL_CHECK=true ./scripts/deploy_prod_tls.sh` 실행 성공
- 내부 상태:
  - backend/frontend/caddy/db 모두 healthy
  - TLS 스택(Caddy reverse proxy) 기동 정상

## 이번 단계에서 확정/개선한 항목
- 운영 기본 뉴스 소스: `NEWS_PROVIDER=google_rss`
- 운영 env 확장:
  - `NEWSAPI_KEY`
  - `OPENAI_API_KEY`
  - `OPENAI_MODEL`
- TLS 헬스체크 스크립트 개선:
  - `TLS_SKIP_EXTERNAL_CHECK=true` 지원
  - 도메인 해석 불안정 환경을 위한 `--resolve` 보조 로직
  - 외부 검증 `curl --max-time` 적용
- 운영 문서 보완:
  - `RUNBOOK_PROD.md`에 공용 도메인 rate-limit 주의사항 및 내부검증 모드 추가

## 외부 HTTPS 최종 검증 보류 사유 (배포 시점 수행)
- 공용 와일드카드 테스트 도메인(`nip.io`, `sslip.io`)은 ACME 발급량 제한(HTTP 429)에 걸릴 수 있음
- 현재 환경에서는 외부 DNS/공인망 경로 검증 제약 존재
- 따라서 외부 HTTPS/API 검증은 실제 운영 네트워크에서 아래 명령으로 수행
  - `./scripts/healthcheck_prod_tls.sh`

## 배포 직전 체크리스트 (운영자용)
1. `.env.prod` 최종값 검증
- `POSTGRES_PASSWORD`, `DATABASE_URL`, `APP_DOMAIN`, `ACME_EMAIL`
- 가능하면 공용 테스트 도메인 대신 자체 도메인 사용

2. 인프라 검증
- DNS A 레코드: `APP_DOMAIN -> 공인 IP`
- 인바운드 포트: `80/tcp`, `443/tcp` 허용

3. 배포/헬스체크 순서
- `./scripts/deploy_prod.sh`
- `./scripts/healthcheck_prod.sh`
- `./scripts/deploy_prod_tls.sh`
- `./scripts/healthcheck_prod_tls.sh`

4. 롤백 준비
- `RUNBOOK_PROD.md`의 롤백 절차 사전 확인
- 최근 백업 파일 존재 여부 확인

## 판정
- "운영 배포 직전 단계" 기준 충족
- 기능/내부 서비스/배포 스크립트 모두 준비 완료
- 남은 작업은 운영 인프라 조건에서의 외부 HTTPS 최종 검증뿐
