import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import get_db
from app.routers import auth, chats, documents, leaves, roles, tickets, users
from app.utils.rag import llm_configured


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not llm_configured():
        logging.getLogger("uvicorn.error").warning(
            "LLM_BASE_URL, LLM_MODEL or LLM_API_KEY is not set: chat will return 503. "
            "Add them to .env and restart the backend."
        )
    yield


app = FastAPI(title="Workmate API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# get_db opens the request's DB session used by `Model.objects`
v1 = APIRouter(prefix="/v1", dependencies=[Depends(get_db)])
v1.include_router(auth.router)
v1.include_router(users.router)
v1.include_router(roles.router)
v1.include_router(documents.router)
v1.include_router(chats.router)
v1.include_router(leaves.router)
v1.include_router(tickets.router)
app.include_router(v1)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
