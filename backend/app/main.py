"""
CHARIOW AI MANAGER - Point d'entrée FastAPI
AI Operating System pour boutique Chariow
"""
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import time

from app.core.config import settings
from app.core.events import lifespan
from app.core.logging import logger
from app.core.exceptions import ChariowException


# ═══════════════════════════════════════════════════════
# Application FastAPI
# ═══════════════════════════════════════════════════════
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI Operating System pour boutique Chariow - Système multi-agents autonomes",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan,
)

# ═══════════════════════════════════════════════════════
# Middleware CORS
# ═══════════════════════════════════════════════════════
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En production: ["https://chariow.com"]
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ═══════════════════════════════════════════════════════
# Middleware de logging des requêtes
# ═══════════════════════════════════════════════════════
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    logger.info(
        f"{request.method} {request.url.path} - {response.status_code} - {duration:.3f}s",
        extra={"extra_data": {
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration": duration,
            "client": request.client.host if request.client else None,
        }}
    )
    return response

# ═══════════════════════════════════════════════════════
# Gestionnaires d'erreur globaux
# ═══════════════════════════════════════════════════════
@app.exception_handler(ChariowException)
async def chariow_exception_handler(request: Request, exc: ChariowException):
    logger.error(f"ChariowException: {exc.message}", extra={"extra_data": exc.details})
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": exc.message,
            "code": exc.code,
            "details": exc.details,
        }
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Une erreur interne est survenue",
            "code": "INTERNAL_ERROR",
            "details": {"message": str(exc)},
        }
    )

# ═══════════════════════════════════════════════════════
# Routers API v1
# ═══════════════════════════════════════════════════════
from app.api.v1 import api_router

app.include_router(api_router, prefix=settings.API_V1_PREFIX)

# ═══════════════════════════════════════════════════════
# Route racine
# ═══════════════════════════════════════════════════════
@app.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs" if settings.DEBUG else None,
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


# ═══════════════════════════════════════════════════════
# Point d'entrée pour uvicorn
# ═══════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
