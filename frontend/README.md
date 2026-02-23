# Frontend

## Run

```bash
cd frontend
npm install
npm run dev
```

Set API base if needed:

```bash
export NEXT_PUBLIC_API_BASE=http://localhost:8000
```

## Deploy (Vercel)
- Vercel 프로젝트 생성 시 Root Directory를 `frontend`로 지정
- Environment Variable:
  - `NEXT_PUBLIC_API_BASE=https://<your-backend-domain>`
- 상세 절차: `../DEPLOY_GITHUB_VERCEL.md`
