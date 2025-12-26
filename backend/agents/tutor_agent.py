"""
Tutor Agent - AI Study Assistant
Handles explanations, quiz generation, and flashcards using Groq LLM
"""
from typing import Optional
from pydantic import BaseModel

from services.llm_service import llm_service


# ========================
# Response Models
# ========================

class ExplanationResponse(BaseModel):
    """Structured response for explanations"""
    topic: str
    explanation: str
    key_points: list[str]
    difficulty: str


class QuizQuestion(BaseModel):
    """Single quiz question"""
    question: str
    options: list[str]
    correct_answer: str
    explanation: str


class QuizResponse(BaseModel):
    """Structured response for quiz"""
    topic: str
    questions: list[QuizQuestion]
    total_questions: int


class Flashcard(BaseModel):
    """Single flashcard"""
    front: str
    back: str


class FlashcardResponse(BaseModel):
    """Structured response for flashcards"""
    topic: str
    flashcards: list[Flashcard]
    total_cards: int


class TutorResponse(BaseModel):
    """Complete tutor response"""
    success: bool
    input_type: str
    explanation: Optional[ExplanationResponse] = None
    quiz: Optional[QuizResponse] = None
    flashcards: Optional[FlashcardResponse] = None
    error: Optional[str] = None


# ========================
# Tutor Agent Class
# ========================

class TutorAgent:
    """
    AI Tutor Agent for study assistance.
    
    Capabilities:
    - Generate explanations for any topic
    - Create quiz questions from content
    - Generate flashcards for memorization
    """
    
    def __init__(self):
        """Initialize the tutor agent"""
        self.name = "AI Study Tutor"
        self.llm = llm_service
    
    async def process_input(
        self,
        content: str,
        input_type: str = "text",
        generate_quiz: bool = False,
        generate_flashcards: bool = False
    ) -> dict:
        """
        Process user input and generate study materials.
        
        Args:
            content: The study content (text, extracted PDF text, or image description)
            input_type: Type of input ("text", "pdf", "image")
            generate_quiz: Whether to generate quiz questions
            generate_flashcards: Whether to generate flashcards
        
        Returns:
            Structured JSON response with explanation, quiz, and/or flashcards
        """
        response = {
            "success": True,
            "input_type": input_type,
            "explanation": None,
            "quiz": None,
            "flashcards": None,
            "error": None
        }
        
        try:
            # Always generate explanation
            response["explanation"] = await self.generate_explanation(content)
            
            # Generate quiz if requested
            if generate_quiz:
                response["quiz"] = await self.generate_quiz(content)
            
            # Generate flashcards if requested
            if generate_flashcards:
                response["flashcards"] = await self.generate_flashcards(content)
                
        except Exception as e:
            response["success"] = False
            response["error"] = str(e)
        
        return response
    
    async def generate_explanation(self, content: str) -> dict:
        """
        Generate a detailed explanation for the given content.
        
        Args:
            content: Topic or content to explain
        
        Returns:
            ExplanationResponse as dict
        """
        prompt = f"""You are an expert tutor. Explain the following topic clearly and concisely.

Topic/Content:
{content}

Respond in this exact JSON format:
{{
    "topic": "Brief topic title",
    "explanation": "Clear, detailed explanation",
    "key_points": ["Point 1", "Point 2", "Point 3"],
    "difficulty": "beginner/intermediate/advanced"
}}"""
        
        result = await self.llm.generate(prompt, response_format="json")
        
        if result["success"]:
            return result["content"]
        else:
            return {
                "topic": content[:50],
                "explanation": "Unable to generate explanation. Please try again.",
                "key_points": [],
                "difficulty": "unknown"
            }
    
    async def generate_quiz(self, content: str, num_questions: int = 3) -> dict:
        """
        Generate quiz questions from content.
        
        Args:
            content: Study material to create questions from
            num_questions: Number of questions to generate
        
        Returns:
            QuizResponse as dict
        """
        prompt = f"""You are a quiz master. Create {num_questions} multiple-choice questions based on this content.

Content:
{content}

Respond in this exact JSON format:
{{
    "topic": "Quiz topic",
    "questions": [
        {{
            "question": "Question text?",
            "options": ["A) Option 1", "B) Option 2", "C) Option 3", "D) Option 4"],
            "correct_answer": "A) Option 1",
            "explanation": "Why this is correct"
        }}
    ],
    "total_questions": {num_questions}
}}"""
        
        result = await self.llm.generate(prompt, response_format="json")
        
        if result["success"]:
            return result["content"]
        else:
            return {
                "topic": content[:50],
                "questions": [],
                "total_questions": 0
            }
    
    async def generate_flashcards(self, content: str, num_cards: int = 5) -> dict:
        """
        Generate flashcards for memorization.
        
        Args:
            content: Study material to create flashcards from
            num_cards: Number of flashcards to generate
        
        Returns:
            FlashcardResponse as dict
        """
        # Placeholder - will integrate with LLM in Phase 2+
        prompt = f"""You are a study assistant. Create {num_cards} flashcards based on this content.

Content:
{content}

Respond in this exact JSON format:
{{
    "topic": "Flashcard topic",
    "flashcards": [
        {{
            "front": "Question or term",
            "back": "Answer or definition"
        }}
    ],
    "total_cards": {num_cards}
}}"""
        
        result = await self.llm.generate(prompt, response_format="json")
        
        if result["success"]:
            return result["content"]
        else:
            return {
                "topic": content[:50],
                "flashcards": [],
                "total_cards": 0
            }
    
    def get_status(self) -> dict:
        """Get agent status"""
        return {
            "name": self.name,
            "llm_status": self.llm.get_status(),
            "capabilities": ["explanation", "quiz", "flashcards"]
        }


# Singleton instance
tutor_agent = TutorAgent()
