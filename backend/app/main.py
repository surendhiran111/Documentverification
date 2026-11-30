"""Main FastAPI application entry point for CertiVerify AI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

from app.api import analytics, auth, certificates, institutions, reports, settings as settings_api, users, verifications
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import limiter
from app.services.seed_data import seed_database
from app.services.ws_manager import ws_manager

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure database tables exist and initial seed data is loaded
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Intelligent Certificate Verification and Forgery Detection Platform",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(certificates.router)
app.include_router(verifications.router)
app.include_router(institutions.router)
app.include_router(reports.router)
app.include_router(analytics.router)
app.include_router(users.router)
app.include_router(settings_api.router)


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": settings.APP_NAME, "version": settings.APP_VERSION}


@app.websocket("/ws/verifications/{verification_id}")
async def verification_progress_ws(websocket: WebSocket, verification_id: str):
    """Real-time WebSocket stream for 10-step certificate verification progress."""
    await ws_manager.connect(websocket, verification_id)
    try:
        while True:
            # Keep connection alive; echo ping
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, verification_id)


@app.websocket("/ws/events")
async def global_events_ws(websocket: WebSocket):
    """Global WebSocket stream for dashboard live verification updates."""
    await ws_manager.connect(websocket, None)
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, None)
