# GitHub + Vercel 배포 가이드

이 프로젝트는 `frontend`(Next.js)와 `backend`(FastAPI)로 분리되어 있습니다.

- `frontend`는 Vercel에 배포
- `backend`는 Render/Railway/Fly.io 등 별도 서비스에 배포

## 1) GitHub 업로드

```bash
cd "/Users/apple/Documents/New project"
git init
git add .
git commit -m "chore: prepare deployment"
git branch -M main
git remote add origin https://github.com/<YOUR_ID>/<YOUR_REPO>.git
git push -u origin main
```

## 2) Backend 먼저 배포

백엔드 공개 URL이 먼저 필요합니다.

필수 환경변수(최소):

- `DATABASE_URL`
- `CORS_ORIGINS` (예: `https://<your-vercel-domain>`)
- `NEWS_PROVIDER=serpapi`
- `SERPAPI_KEY`
- `OPENAI_API_KEY` (AI 보고서 사용 시)

백엔드 Health 확인:

- `https://<your-backend-domain>/health` -> `{"status":"ok"}`

## 3) Vercel에 Frontend 배포

1. Vercel에서 `New Project` 선택
2. GitHub repo 연결
3. **Root Directory를 `frontend`로 지정**
4. Framework는 Next.js 자동 감지 사용

Vercel 환경변수:

- `NEXT_PUBLIC_API_BASE=https://<your-backend-domain>`

주의:

- 현재 프론트 API 호출은 `${NEXT_PUBLIC_API_BASE}/...` 형태입니다.
- backend에 `/api` prefix가 없다면 `https://<your-backend-domain>` 형태로 넣어야 합니다.

## 4) CORS 설정 맞추기

backend `CORS_ORIGINS`에 아래 도메인을 포함하세요.

- `https://<your-vercel-domain>`
- 커스텀 도메인 사용 시 `https://<your-domain>`

## 5) 커스텀 도메인 연결

Vercel > Project > Settings > Domains에서 도메인 추가 후
DNS를 Vercel 안내대로 설정합니다.

## 6) 배포 후 점검

- 프론트: `https://<your-vercel-domain>`
- 백엔드: `https://<your-backend-domain>/health`
- 기능 점검:
  - 지역 드롭다운(울산 포함, 지정 순서)
  - 뉴스 수집/목록/검색
  - AI 보고서 생성(SWOT/시각화 포함)

## 7) 보안 체크

- `.env`, `.env.prod` 파일은 GitHub에 올리지 않기
- API 키는 Vercel/백엔드 호스팅 환경변수에만 등록
