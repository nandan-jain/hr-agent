# Project instructions

## Response style
- Keep responses short and simple. No long explanations or big tables unless asked.
- Plan before implementing when asked; don't write code during planning.
- Implement only what was asked. No extra features (access filters, history, sources, cancel buttons, extra events, etc.) unless requested; suggest them instead.

## Code structure (whole project)
- Router files contain only route handlers. No DB calls or business logic in routers.
- Each resource gets a service module (`backend/app/services/<area>.py`) with one function per operation (e.g. `list_users`, `get_user`, `update_user`). Routers only call these.
- Model columns: no `Mapped[...]` annotations. Write `email = mapped_column(String(255), nullable=False, unique=True)` with the type and `nullable` always explicit; relationships as `role = relationship("Role", ...)`.
- Write queries Django-style with the `objects` manager (`backend/app/orm.py`) on SQLAlchemy models, e.g. `User.objects.filter(role__name="admin").order_by("-id").first()`, `Q(...) | Q(...)`, `obj.save()`, `obj.delete()`. Don't use raw `select()` / `db.query()` in services.
- Non-DB helpers (file handling, formatting, etc.) go in `backend/app/utils/<area>.py`.
- Use Pydantic models for all input validation: request bodies, query params (`Annotated[Model, Query()]`) and form data (`Annotated[Model, Form()]`). Put field rules and normalization in the models, not in services.

## Frontend
- Every delete (and other destructive action such as cancel) and sign out must ask first with the in-app dialog: `const confirm = useConfirm()` from `frontend/src/components/confirm.tsx`, then `if (await confirm({ title, message })) ...`. Never use the browser's `window.confirm()`. Apply this to every new entity.

## Project goal
- Main product: FastAPI backend (`backend/`) giving RAG chat over `hr_docs/`.
- APIs must be channel-agnostic so they can plug into a website chat, Microsoft Teams, etc.
- `frontend/` (Next.js) is only a demo client.
- Stack runs via `docker-compose.yml`: backend, frontend, Postgres, Redis, Qdrant.
