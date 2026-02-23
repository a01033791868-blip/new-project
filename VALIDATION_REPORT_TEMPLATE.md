# MVP 검증 결과 템플릿

## 환경
- 검증 일시:
- 검증자:
- OS:
- Docker 버전:

## 자동 검증
1. `docker compose up --build -d`
- 결과:

2. `docker compose ps`
- 결과:

3. `docker compose run --rm backend pytest -q`
- 결과:

## 수동 E2E
1. 지역 조회
- 결과:

2. 뉴스 동기화 버튼
- 결과:

3. CSV 업로드(`sample_sales.csv`)
- 결과:

4. 보고서 생성
- 결과:

5. 품질 필터(`min_quality_score=0.8`)
- 결과:

## 장애/이슈
- 이슈:
- 원인:
- 조치:

## 최종 판정
- [ ] 배포 가능
- [ ] 추가 수정 필요
