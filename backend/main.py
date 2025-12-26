"""
Multi-Modal Study Assistant - Main FastAPI Application
"""
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from config import settings
from routes import text, pdf, image, sql_analytics
from services.llm_service import llm_service
from database.setup_db import init_database

app = FastAPI(
    title="Multi-Modal Study Assistant",
    description="An AI-powered study assistant that handles text, PDFs, images, and SQL analytics",
    version="2.0.0"
)

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    init_database()

# CORS middleware for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(text.router, prefix="/api/text", tags=["Text"])
app.include_router(pdf.router, prefix="/api/pdf", tags=["PDF"])
app.include_router(image.router, prefix="/api/image", tags=["Image"])
app.include_router(sql_analytics.router, prefix="/api/sql", tags=["SQL Analytics"])

# Frontend directory
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

# Serve static files (CSS)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
async def serve_frontend():
    """Serve the frontend HTML"""
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/styles.css")
async def serve_css():
    """Serve CSS file"""
    return FileResponse(FRONTEND_DIR / "styles.css")


@app.get("/api/health")
async def health_check():
    """Health check endpoint with LLM status"""
    return {
        "status": "healthy",
        "environment": settings.ENVIRONMENT,
        "debug_mode": settings.DEBUG,
        "llm": llm_service.get_status()
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
