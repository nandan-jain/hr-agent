# Project instructions

## Response style
- Keep responses short and simple. No long explanations or big tables unless asked.
- Plan before implementing when asked; don't write code during planning.

## Project goal
- Main product: FastAPI backend (`backend/`) giving RAG chat over `hr_docs/`.
- APIs must be channel-agnostic so they can plug into a website chat, Microsoft Teams, etc.
- `frontend/` (Next.js) is only a demo client.
- Stack runs via `docker-compose.yml`: backend, frontend, Postgres, Redis, Qdrant.
