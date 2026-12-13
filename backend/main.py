"""Точка входа FastAPI-приложения."""

import logging
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

from core.database import init_db
from routes import admin_settings, applications, behavior_metrics

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Инициализирует схему БД до начала приёма запросов."""
    logger.info("Starting API and checking database connection")
    init_db()
    logger.info("API is ready")
    yield
    logger.info("API stopped")


app = FastAPI(
    title="Aurelia Applications API",
    version="1.0.0",
    description="Приватный API учебного сервиса заявок.",
    lifespan=lifespan,
)

cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin_settings.router)
app.include_router(applications.router)
app.include_router(behavior_metrics.router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Проверка живости контейнера."""
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def api_root() -> dict[str, str]:
    """Короткая информация о приватном API."""
    return {
        "service": "Aurelia Applications API",
        "docs": "/docs",
        "health": "/health",
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Логирует необработанные исключения, чтобы они были видны в docker logs."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal Server Error"},
    )


def custom_openapi() -> dict[str, Any]:
    """Добавляет публичный префикс API для корректной работы Swagger UI."""
    if app.openapi_schema:
        return app.openapi_schema

    schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    public_api_prefix = os.getenv("PUBLIC_API_PREFIX", "/api").strip()
    if public_api_prefix:
        schema["servers"] = [
            {
                "url": public_api_prefix,
                "description": "Приватный бэкенд через Nginx",
            }
        ]

    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi
