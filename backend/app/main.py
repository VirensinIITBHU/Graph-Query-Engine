import logging
import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.api import chat, graph, imports  # noqa: E402
from app.db import close_all, read_session  # noqa: E402

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = FastAPI(title="SAP O2C Graph Query API", version="2.0.0")

origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-Import-Key"],
)

app.include_router(chat.router, prefix="/api")
app.include_router(graph.router, prefix="/api")
app.include_router(imports.router, prefix="/api")


@app.get("/")
def read_root():
    return {"status": "Backend is running! The Graph is awake."}


@app.get("/api/health")
def health():
    """Reports whether the database answers. Used by Docker and the frontend's status banner."""
    try:
        with read_session() as session:
            session.run("RETURN 1").consume()
    except Exception:
        raise HTTPException(status_code=503, detail="Database is not reachable.")
    return {"status": "ok", "database": "ok"}


@app.on_event("shutdown")
def shutdown():
    close_all()
