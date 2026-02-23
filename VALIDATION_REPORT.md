# MVP 검증 결과

## 환경
- 검증 일시: 2026-02-20 12:20:52 +0900
- 검증자: Codex
- OS: macOS
- 런타임: Colima + Docker Engine
- Docker: 29.2.1
- Docker Compose: 5.0.2 (`docker-compose`)

## 자동 검증
1. `./scripts/validate_docker_mvp.sh`
- 결과: 성공

2. 컨테이너 상태
- 결과: `db/backend/frontend` 모두 `Up`, `db/backend` healthcheck `healthy`

3. 백엔드 테스트
- 결과: `8 passed, 2 warnings`
- 경고: FastAPI `on_event` deprecation 경고 2건

## API 동작 확인 (컨테이너 내부 호출)
1. Health
- 결과: `{"status":"ok"}`

2. 뉴스 동기화
- 결과: 정상 응답 (`inserted/scanned/filtered_out/duplicate_skipped/quality_rejected` 필드 확인)

3. CSV 업로드 + 매출 요약
- 결과: 업로드 성공, `sales/summary` 반영 확인 (`total_sales=3300000.0`, `tx_count=1`)

4. 보고서 생성
- 결과: 생성 성공 (`/reports/generate` 200, `evidence_news_ids` 포함)

## 장애/이슈 및 조치
- 이슈1: Docker Desktop Cask 설치 시 sudo 비밀번호 요구
- 조치1: `docker + docker-compose + colima` 경로로 대체 설치

- 이슈2: backend 컨테이너 시작 실패 (compose command 내 Python one-liner 문법 오류)
- 조치2: `docker-compose.yml` backend command 단순화

- 이슈3: 일회성 테스트 컨테이너에서 `pytest`/`app` import 실패
- 조치3: 테스트 명령을 `pip install -r requirements.txt && PYTHONPATH=/app pytest -q`로 고정

## 최종 판정
- [x] 배포 가능 (MVP 기준)
- [ ] 추가 수정 필요

## 후속 권장사항
1. FastAPI lifespan 패턴으로 `@app.on_event` 교체 (deprecation 대응)
2. backend 이미지를 Dockerfile 기반으로 고정해 매 실행 시 `pip install` 비용 제거
