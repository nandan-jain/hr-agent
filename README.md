# Workmate

AI workplace assistant: chat over company documents, leave requests and IT tickets.

| Folder      | What                                  |
| ----------- | ------------------------------------- |
| `frontend/` | Next.js (App Router, TypeScript, Tailwind) |
| `backend/`  | FastAPI (Python, managed with uv)     |
| `hr_docs/`  | Source documents for retrieval        |

## Run with Docker

```powershell
docker compose up -d --build
```

| Service    | URL / port                          | Image                         |
| ---------- | ----------------------------------- | ----------------------------- |
| frontend   | http://localhost:3000               | node:24-alpine (standalone)   |
| backend    | http://localhost:8000/docs          | python:3.14-slim + uv         |
| postgres   | localhost:5432 (postgres/postgres)  | postgres:19-alpine            |
| redis      | localhost:6379                      | redis:8-alpine                |
| qdrant     | http://localhost:6333/dashboard     | qdrant/qdrant:v1.20.2-unprivileged |

Default admin login: `admin@example.com` / `admin123` (set `ADMIN_EMAIL` / `ADMIN_PASSWORD` before the first start to change it).

Copy `.env.example` to `.env` to change credentials. Stop with `docker compose down` (add `-v` to wipe data).

## Run locally (without Docker)

Backend (http://localhost:8000):

```powershell
cd backend; uv sync; uv run fastapi dev app/main.py
```

Frontend (http://localhost:3000):

```powershell
cd frontend; npm install; npm run dev
```
