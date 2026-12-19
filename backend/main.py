from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import UPLOAD_DIR
from backend.database import initialize_database
from backend.routes import applications, auth, candidates, chat, dashboard, jobs, resumes


@asynccontextmanager
async def lifespan(_: FastAPI):
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    initialize_database()
    yield


app = FastAPI(
    title="ResumeAI",
    version="1.0.0",
    description="Local recruitment platform with explainable resume matching.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (auth.router, jobs.router, candidates.router, applications.router, resumes.router, dashboard.router, chat.router):
    app.include_router(router)


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "ResumeAI", "storage": "SQLite and local filesystem"}
