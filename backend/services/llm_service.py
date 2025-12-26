"""
LLM Service - Groq API Integration
Handles all AI text generation for the study assistant
"""
import json
from typing import Optional
from groq import Groq

from config import settings


class LLMService:
    """
    Service for interacting with Groq LLM.
    
    Capabilities:
    - Text generation with structured JSON output
    - Difficulty-adjusted explanations
    - Quiz and flashcard generation
    """
    
    def __init__(self):
        """Initialize the Groq LLM service"""
        self.api_key = settings.GROQ_API_KEY
        self.model = settings.GROQ_MODEL
        self.client = None
        
        if self.api_key:
            self.client = Groq(api_key=self.api_key)
    
    @property
    def is_configured(self) -> bool:
        """Check if the service is properly configured"""
        return self.client is not None
    
    async def generate(
        self, 
        prompt: str, 
        response_format: str = "text",
        max_tokens: int = 2000,
        temperature: float = 0.7
    ) -> dict:
        """
        Generate text from a prompt using Groq.
        
        Args:
            prompt: The input prompt
            response_format: "text" or "json"
            max_tokens: Maximum tokens to generate
            temperature: Creativity (0-1)
        
        Returns:
            Dict with success status and content
        """
        if not self.is_configured:
            return {
                "success": False,
                "content": None,
                "error": "LLM service not configured. Check GROQ_API_KEY."
            }
        
        try:
            messages = [{"role": "user", "content": prompt}]
            
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature
            )
            
            content = completion.choices[0].message.content
            
            # Parse JSON if requested
            if response_format == "json":
                try:
                    # Extract JSON from response (handle markdown code blocks)
                    if "```json" in content:
                        content = content.split("```json")[1].split("```")[0]
                    elif "```" in content:
                        content = content.split("```")[1].split("```")[0]
                    content = json.loads(content.strip())
                except json.JSONDecodeError:
                    # Return raw content if JSON parsing fails
                    pass
            
            return {
                "success": True,
                "content": content,
                "model": self.model,
                "error": None
            }
            
        except Exception as e:
            return {
                "success": False,
                "content": None,
                "error": str(e)
            }
    
    async def explain_topic(
        self, 
        topic: str, 
        difficulty: str = "intermediate"
    ) -> dict:
        """
        Generate an explanation for a topic.
        
        Args:
            topic: The topic to explain
            difficulty: beginner, intermediate, or advanced
        
        Returns:
            Structured explanation
        """
        difficulty_prompts = {
            "beginner": "Explain like I'm 10 years old. Use simple words and analogies.",
            "intermediate": "Explain clearly with examples. Assume basic knowledge.",
            "advanced": "Provide in-depth technical explanation with nuances."
        }
        
        prompt = f"""You are an expert tutor. {difficulty_prompts.get(difficulty, difficulty_prompts['intermediate'])}

Topic: {topic}

Respond in this exact JSON format:
{{
    "topic": "Topic title",
    "difficulty": "{difficulty}",
    "explanation": "Clear explanation here",
    "key_points": ["Point 1", "Point 2", "Point 3", "Point 4", "Point 5"],
    "example": "A practical example",
    "analogy": "A relatable analogy (for beginners)",
    "next_topics": ["Related topic 1", "Related topic 2"]
}}"""
        
        return await self.generate(prompt, response_format="json")
    
    async def generate_quiz(
        self, 
        content: str, 
        num_questions: int = 5,
        difficulty: str = "intermediate"
    ) -> dict:
        """
        Generate quiz questions from content.
        
        Args:
            content: Study material
            num_questions: Number of questions (1-10)
            difficulty: Question difficulty level
        
        Returns:
            Quiz with MCQs
        """
        prompt = f"""You are a quiz master. Create {num_questions} multiple-choice questions based on this content.
Difficulty level: {difficulty}

Content:
{content}

Respond in this exact JSON format:
{{
    "topic": "Quiz topic based on content",
    "difficulty": "{difficulty}",
    "questions": [
        {{
            "id": 1,
            "question": "Question text?",
            "options": ["A) Option 1", "B) Option 2", "C) Option 3", "D) Option 4"],
            "correct_answer": "A",
            "explanation": "Why A is correct"
        }}
    ],
    "total_questions": {num_questions}
}}"""
        
        return await self.generate(prompt, response_format="json")
    
    async def generate_flashcards(
        self, 
        content: str, 
        num_cards: int = 5
    ) -> dict:
        """
        Generate flashcards from content.
        
        Args:
            content: Study material
            num_cards: Number of flashcards (1-20)
        
        Returns:
            Flashcards with front/back pairs
        """
        prompt = f"""Create {num_cards} study flashcards based on this content.
Each flashcard should have a question/term on the front and answer/definition on the back.

Content:
{content}

Respond in this exact JSON format:
{{
    "topic": "Flashcard topic",
    "flashcards": [
        {{
            "id": 1,
            "front": "Question or term",
            "back": "Answer or definition"
        }}
    ],
    "total_cards": {num_cards}
}}"""
        
        return await self.generate(prompt, response_format="json")
    
    async def generate_summary(
        self, 
        content: str, 
        max_points: int = 5
    ) -> dict:
        """
        Generate a summary of content.
        
        Args:
            content: Text to summarize
            max_points: Maximum key points
        
        Returns:
            Structured summary
        """
        prompt = f"""Summarize the following content into key takeaways.

Content:
{content}

Respond in this exact JSON format:
{{
    "title": "Summary title",
    "summary": "Brief 2-3 sentence overview",
    "key_takeaways": ["Takeaway 1", "Takeaway 2", "Takeaway 3"],
    "main_concepts": ["Concept 1", "Concept 2"],
    "word_count_original": {len(content.split())},
    "difficulty_assessment": "beginner/intermediate/advanced"
}}"""
        
        return await self.generate(prompt, response_format="json")
    
    async def analyze_image_description(
        self, 
        description: str
    ) -> dict:
        """
        Analyze and explain content from an image description (OCR text).
        
        Args:
            description: Extracted text or description from image
        
        Returns:
            Analysis and explanation
        """
        prompt = f"""Analyze this text extracted from an image (could be notes, diagram labels, or handwritten content).
Explain any concepts, formulas, or ideas present.

Extracted text:
{description}

Respond in this exact JSON format:
{{
    "content_type": "notes/diagram/formula/handwritten/other",
    "main_topic": "Identified topic",
    "explanation": "Detailed explanation of the content",
    "key_elements": ["Element 1", "Element 2"],
    "suggestions": ["Study suggestion 1", "Study suggestion 2"]
}}"""
        
        return await self.generate(prompt, response_format="json")
    
    def get_status(self) -> dict:
        """Get service status"""
        return {
            "configured": self.is_configured,
            "model": self.model,
            "provider": "Groq"
        }


# Singleton instance
llm_service = LLMService()
