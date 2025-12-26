"""
PDF Processing Routes - Upload, extract, and analyze PDFs
"""
import io
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum

from services.llm_service import llm_service

router = APIRouter()

# Try to import PyPDF2, provide fallback if not installed
try:
    from PyPDF2 import PdfReader
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False


class DifficultyLevel(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


# ========================
# Helper Functions
# ========================

def extract_text_from_pdf(file_bytes: bytes) -> tuple[str, int]:
    """Extract text from PDF bytes. Returns (text, page_count)"""
    if not PDF_SUPPORT:
        raise HTTPException(
            status_code=503,
            detail="PDF support not installed. Run: pip install PyPDF2"
        )
    
    try:
        pdf_reader = PdfReader(io.BytesIO(file_bytes))
        text = ""
        page_count = len(pdf_reader.pages)
        
        # Limit pages for very large PDFs
        max_pages = min(page_count, 50)
        
        for i, page in enumerate(pdf_reader.pages[:max_pages]):
            try:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n\n"
            except Exception:
                continue  # Skip pages that fail
        
        return text.strip(), page_count
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read PDF: {str(e)}")


# ========================
# Endpoints
# ========================

@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    """
    Upload a PDF file and extract its text content.
    
    Returns extracted text and metadata.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    
    contents = await file.read()
    file_size = len(contents)
    
    # Check file size (50MB limit)
    if file_size > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF too large. Max 50MB.")
    
    # Extract text from PDF
    extracted_text, page_count = extract_text_from_pdf(contents)
    
    return {
        "success": True,
        "filename": file.filename,
        "size_bytes": file_size,
        "page_count": page_count,
        "text_preview": extracted_text[:500] + "..." if len(extracted_text) > 500 else extracted_text,
        "text_length": len(extracted_text),
        "full_text": extracted_text
    }


@router.post("/analyze")
async def analyze_pdf(
    file: UploadFile = File(...),
    difficulty: str = Form(default="intermediate"),
    generate_quiz: bool = Form(default=False),
    generate_flashcards: bool = Form(default=False),
    generate_summary: bool = Form(default=True)
):
    """
    Upload and analyze a PDF with AI.
    
    - **file**: PDF file to analyze
    - **difficulty**: Explanation difficulty (beginner/intermediate/advanced)
    - **generate_quiz**: Include quiz questions
    - **generate_flashcards**: Include flashcards
    - **generate_summary**: Include summary (default: true)
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")
    
    if not llm_service.is_configured:
        raise HTTPException(status_code=503, detail="LLM service not configured")
    
    # Read and extract text
    contents = await file.read()
    
    # Check file size (50MB limit)
    if len(contents) > 50 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF too large. Max 50MB.")
    
    extracted_text, page_count = extract_text_from_pdf(contents)
    
    if len(extracted_text) < 20:
        raise HTTPException(
            status_code=400, 
            detail="Could not extract text from PDF. This may be a scanned/image-based PDF which requires OCR."
        )
    
    # Truncate if too long (Groq has token limits)
    max_chars = 8000
    analysis_text = extracted_text[:max_chars] if len(extracted_text) > max_chars else extracted_text
    
    response = {
        "success": True,
        "filename": file.filename,
        "text_length": len(extracted_text),
        "analyzed_length": len(analysis_text),
        "explanation": None,
        "summary": None,
        "quiz": None,
        "flashcards": None
    }
    
    # Generate explanation
    explanation_result = await llm_service.explain_topic(
        f"Explain the following content from a PDF document:\n\n{analysis_text}",
        difficulty=difficulty
    )
    if explanation_result["success"]:
        response["explanation"] = explanation_result["content"]
    
    # Generate summary if requested
    if generate_summary:
        summary_result = await llm_service.generate_summary(analysis_text)
        if summary_result["success"]:
            response["summary"] = summary_result["content"]
    
    # Generate quiz if requested
    if generate_quiz:
        quiz_result = await llm_service.generate_quiz(
            analysis_text,
            num_questions=5,
            difficulty=difficulty
        )
        if quiz_result["success"]:
            response["quiz"] = quiz_result["content"]
    
    # Generate flashcards if requested
    if generate_flashcards:
        flashcard_result = await llm_service.generate_flashcards(analysis_text, num_cards=5)
        if flashcard_result["success"]:
            response["flashcards"] = flashcard_result["content"]
    
    return response


@router.get("/status")
async def pdf_status():
    """Check PDF processing service status"""
    return {
        "service": "pdf",
        "status": "operational",
        "pdf_support": PDF_SUPPORT,
        "llm": llm_service.get_status()
    }
