from fastapi import APIRouter, Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db import get_db
from app.routers import auth, documents, roles, users

app = FastAPI(title="RAG API")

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
app.include_router(v1)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
