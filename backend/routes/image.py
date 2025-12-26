"""
Image Processing Routes - Upload, OCR, and analyze images
"""
import io
import base64
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import Optional
from enum import Enum

from services.llm_service import llm_service

router = APIRouter()

# Try to import image processing libraries
try:
    from PIL import Image
    PIL_SUPPORT = True
except ImportError:
    PIL_SUPPORT = False

try:
    import pytesseract
    # Configure Tesseract path for Windows
    import os
    tesseract_paths = [
        r'C:\Program Files\Tesseract-OCR\tesseract.exe',
        r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
        os.path.expanduser(r'~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe')
    ]
    for path in tesseract_paths:
        if os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path
            break
    OCR_SUPPORT = True
except ImportError:
    OCR_SUPPORT = False


ALLOWED_IMAGE_TYPES = ["image/png", "image/jpeg", "image/jpg", "image/webp"]
ALLOWED_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.webp']


class DifficultyLevel(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"


# ========================
# Helper Functions
# ========================

def validate_image(file: UploadFile) -> None:
    """Validate uploaded image file"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    if not any(file.filename.lower().endswith(ext) for ext in ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=400,
            detail=f"File must be an image ({', '.join(ALLOWED_EXTENSIONS)})"
        )


def extract_text_from_image(image_bytes: bytes) -> str:
    """Extract text from image using OCR"""
    if not PIL_SUPPORT:
        raise HTTPException(status_code=503, detail="PIL not installed - cannot process image")
    
    if not OCR_SUPPORT:
        raise HTTPException(status_code=503, detail="Tesseract OCR not installed - text extraction unavailable")
    
    try:
        image = Image.open(io.BytesIO(image_bytes))
        text = pytesseract.image_to_string(image)
        extracted = text.strip()
        if not extracted:
            raise HTTPException(status_code=400, detail="No text found in image. Make sure the image contains readable text.")
        return extracted
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR failed: {str(e)}")


def get_image_info(image_bytes: bytes) -> dict:
    """Get image metadata"""
    if not PIL_SUPPORT:
        return {"error": "PIL not installed"}
    
    try:
        image = Image.open(io.BytesIO(image_bytes))
        return {
            "width": image.width,
            "height": image.height,
            "format": image.format,
            "mode": image.mode
        }
    except Exception as e:
        return {"error": str(e)}


# ========================
# Endpoints
# ========================

@router.post("/upload")
async def upload_image(file: UploadFile = File(...)):
    """
    Upload an image file.
    
    Returns image metadata and OCR text if available.
    """
    validate_image(file)
    
    contents = await file.read()
    file_size = len(contents)
    
    # Get image info
    image_info = get_image_info(contents)
    
    # Extract text via OCR
    extracted_text = extract_text_from_image(contents)
    
    return {
        "success": True,
        "filename": file.filename,
        "size_bytes": file_size,
        "content_type": file.content_type,
        "image_info": image_info,
        "ocr_text": extracted_text if extracted_text else None,
        "ocr_available": OCR_SUPPORT
    }


@router.post("/analyze")
async def analyze_image(
    file: UploadFile = File(...),
    difficulty: str = Form(default="intermediate"),
    generate_quiz: bool = Form(default=False),
    generate_flashcards: bool = Form(default=False),
    description: str = Form(default="")
):
    """
    Upload and analyze an image with AI.
    
    - **file**: Image file (PNG, JPG, JPEG, WEBP)
    - **difficulty**: Explanation difficulty level
    - **generate_quiz**: Include quiz questions from content
    - **generate_flashcards**: Include flashcards
    - **description**: Optional description of what's in the image
    
    Works best with:
    - Diagrams and charts
    - Handwritten notes
    - Screenshots of text
    - Educational images
    """
    validate_image(file)
    
    if not llm_service.is_configured:
        raise HTTPException(status_code=503, detail="LLM service not configured")
    
    contents = await file.read()
    
    # Get image info
    image_info = get_image_info(contents)
    
    # Extract text using OCR (will raise error if fails)
    extracted_text = extract_text_from_image(contents)
    
    response = {
        "success": True,
        "filename": file.filename,
        "image_info": image_info,
        "ocr_text": extracted_text,
        "ocr_available": OCR_SUPPORT,
        "analysis": None,
        "explanation": None,
        "quiz": None,
        "flashcards": None
    }
    
    # Generate explanation from OCR text
    explanation_result = await llm_service.explain_topic(
        f"Explain this content extracted from an image:\n\n{extracted_text}",
        difficulty=difficulty
    )
    if explanation_result["success"]:
        response["explanation"] = explanation_result["content"]
    else:
        raise HTTPException(status_code=500, detail=f"AI analysis failed: {explanation_result.get('error', 'Unknown error')}")
    
    # Analyze the content
    analysis_result = await llm_service.analyze_image_description(extracted_text)
    if analysis_result["success"]:
        response["analysis"] = analysis_result["content"]
    
    # Generate quiz if requested
    if generate_quiz:
        quiz_result = await llm_service.generate_quiz(
            extracted_text,
            num_questions=3,
            difficulty=difficulty
        )
        if quiz_result["success"]:
            response["quiz"] = quiz_result["content"]
    
    # Generate flashcards if requested
    if generate_flashcards:
        flashcard_result = await llm_service.generate_flashcards(
            extracted_text,
            num_cards=3
        )
        if flashcard_result["success"]:
            response["flashcards"] = flashcard_result["content"]
    
    # Add note if OCR not available
    if not OCR_SUPPORT:
        response["note"] = "OCR not available. For better image analysis, install Tesseract OCR or provide a description of the image content."
    
    return response


@router.post("/describe")
async def describe_image(
    file: UploadFile = File(...),
    question: str = Form(default="What is shown in this image?")
):
    """
    Get AI description/analysis of an image.
    
    - **file**: Image file
    - **question**: Specific question about the image
    
    Note: Uses OCR text extraction. For images without text,
    results may be limited.
    """
    validate_image(file)
    
    if not llm_service.is_configured:
        raise HTTPException(status_code=503, detail="LLM service not configured")
    
    contents = await file.read()
    extracted_text = extract_text_from_image(contents)
    
    if extracted_text and not extracted_text.startswith("["):
        prompt = f"""Based on this text extracted from an image, answer the question.

Extracted text from image:
{extracted_text}

Question: {question}

Provide a helpful, detailed response."""
        
        result = await llm_service.generate(prompt)
        
        if result["success"]:
            return {
                "success": True,
                "question": question,
                "extracted_text": extracted_text,
                "answer": result["content"]
            }
        else:
            raise HTTPException(status_code=500, detail=result["error"])
    else:
        return {
            "success": False,
            "message": "Could not extract text from image",
            "suggestion": "Upload an image with visible text (notes, diagrams with labels, etc.)"
        }


@router.get("/status")
async def image_status():
    """Check image processing service status"""
    return {
        "service": "image",
        "status": "operational",
        "pil_support": PIL_SUPPORT,
        "ocr_support": OCR_SUPPORT,
        "llm": llm_service.get_status()
    }
