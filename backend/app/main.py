import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.config.settings import settings
from app.core.database import init_db
from app.core.logging import app_logger, configure_logging
from app.middleware.error_handling import register_exception_handlers
from app.middleware.logging_middleware import RequestLoggingMiddleware
from app.websocket.notifications_ws import router as notifications_ws_router
from app.websocket.redis_broadcaster import start_subscriber_loop


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    app_logger.info(f"Starting {settings.APP_NAME} ({settings.APP_ENV})")
    await init_db()
    subscriber_task = asyncio.create_task(start_subscriber_loop())
    yield
    subscriber_task.cancel()
    app_logger.info("Shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API for the Climate Disaster Intelligence Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# ---- CORS: must exactly match the Vite dev server / production frontend origin(s) ----
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RequestLoggingMiddleware)
register_exception_handlers(app)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications_ws_router)


@app.get("/api/health", tags=["Health"])
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}


@app.get("/", tags=["Health"])
async def root():
    return {"message": f"{settings.APP_NAME} API is running. See /api/docs for documentation."}
