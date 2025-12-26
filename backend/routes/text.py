"""
Text Processing Routes - AI-powered text analysis
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum

from services.llm_service import llm_service

router = APIRouter()


# ========================
# Enums & Models
# ========================

class DifficultyLevel(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


class TextAnalyzeRequest(BaseModel):
    """Request for text analysis/explanation"""
    content: str = Field(..., min_length=1, description="Topic or text to analyze")
    difficulty: DifficultyLevel = Field(default=DifficultyLevel.intermediate)
    generate_quiz: bool = Field(default=False)
    generate_flashcards: bool = Field(default=False)


class QuizRequest(BaseModel):
    """Request for quiz generation"""
    content: str = Field(..., min_length=10, description="Content to generate quiz from")
    num_questions: int = Field(default=5, ge=1, le=10)
    difficulty: DifficultyLevel = Field(default=DifficultyLevel.intermediate)


class FlashcardRequest(BaseModel):
    """Request for flashcard generation"""
    content: str = Field(..., min_length=10, description="Content to generate flashcards from")
    num_cards: int = Field(default=5, ge=1, le=20)


class SummaryRequest(BaseModel):
    """Request for text summary"""
    content: str = Field(..., min_length=20, description="Text to summarize")
    max_points: int = Field(default=5, ge=3, le=10)


# ========================
# Endpoints
# ========================

@router.post("/analyze")
async def analyze_text(request: TextAnalyzeRequest):
    """
    Analyze text and generate AI explanation.
    
    - **content**: Topic or text to explain
    - **difficulty**: beginner, intermediate, or advanced
    - **generate_quiz**: Include quiz questions
    - **generate_flashcards**: Include flashcards
    """
    if not llm_service.is_configured:
        raise HTTPException(
            status_code=503, 
            detail="LLM service not configured. Check GROQ_API_KEY in .env"
        )
    
    response = {
        "success": True,
        "input": request.content[:100] + "..." if len(request.content) > 100 else request.content,
        "difficulty": request.difficulty.value,
        "explanation": None,
        "quiz": None,
        "flashcards": None
    }
    
    # Generate explanation
    explanation_result = await llm_service.explain_topic(
        request.content, 
        difficulty=request.difficulty.value
    )
    
    if explanation_result["success"]:
        response["explanation"] = explanation_result["content"]
    else:
        response["success"] = False
        response["error"] = explanation_result["error"]
        return response
    
    # Generate quiz if requested
    if request.generate_quiz:
        quiz_result = await llm_service.generate_quiz(
            request.content,
            num_questions=5,
            difficulty=request.difficulty.value
        )
        if quiz_result["success"]:
            response["quiz"] = quiz_result["content"]
    
    # Generate flashcards if requested
    if request.generate_flashcards:
        flashcard_result = await llm_service.generate_flashcards(
            request.content,
            num_cards=5
        )
        if flashcard_result["success"]:
            response["flashcards"] = flashcard_result["content"]
    
    return response


@router.post("/quiz")
async def generate_quiz(request: QuizRequest):
    """
    Generate quiz questions from content.
    
    - **content**: Study material to create quiz from
    - **num_questions**: Number of questions (1-10)
    - **difficulty**: Question difficulty level
    """
    if not llm_service.is_configured:
        raise HTTPException(status_code=503, detail="LLM service not configured")
    
    result = await llm_service.generate_quiz(
        request.content,
        num_questions=request.num_questions,
        difficulty=request.difficulty.value
    )
    
    if result["success"]:
        return {
            "success": True,
            "quiz": result["content"]
        }
    else:
        raise HTTPException(status_code=500, detail=result["error"])


@router.post("/flashcards")
async def generate_flashcards(request: FlashcardRequest):
    """
    Generate flashcards from content.
    
    - **content**: Study material to create flashcards from
    - **num_cards**: Number of flashcards (1-20)
    """
    if not llm_service.is_configured:
        raise HTTPException(status_code=503, detail="LLM service not configured")
    
    result = await llm_service.generate_flashcards(
        request.content,
        num_cards=request.num_cards
    )
    
    if result["success"]:
        return {
            "success": True,
            "flashcards": result["content"]
        }
    else:
        raise HTTPException(status_code=500, detail=result["error"])


@router.post("/summarize")
async def summarize_text(request: SummaryRequest):
    """
    Generate a summary of text content.
    
    - **content**: Text to summarize
    - **max_points**: Maximum key takeaways
    """
    if not llm_service.is_configured:
        raise HTTPException(status_code=503, detail="LLM service not configured")
    
    result = await llm_service.generate_summary(
        request.content,
        max_points=request.max_points
    )
    
    if result["success"]:
        return {
            "success": True,
            "summary": result["content"]
        }
    else:
        raise HTTPException(status_code=500, detail=result["error"])


@router.get("/status")
async def text_status():
    """Check text processing service status"""
    return {
        "service": "text",
        "status": "operational",
        "llm": llm_service.get_status()
    }
