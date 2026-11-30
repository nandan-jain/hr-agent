# RAG

| Folder      | What                                  |
| ----------- | ------------------------------------- |
| `frontend/` | Next.js (App Router, TypeScript, Tailwind) |
| `backend/`  | FastAPI (Python, managed with uv)     |
| `hr_docs/`  | Source documents for retrieval        |

## Run locally

Backend (http://localhost:8000):

```powershell
cd backend; uv sync; uv run fastapi dev app/main.py
```

Frontend (http://localhost:3000):

```powershell
cd frontend; npm install; npm run dev
```
