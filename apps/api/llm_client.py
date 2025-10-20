"""
Simple Gemini API client for chat agent.
"""
import logging
import os
import google.generativeai as genai

logger = logging.getLogger(__name__)


class GeminiClient:
    """Minimal Gemini API wrapper."""
    
    def __init__(self, api_key: str = None, model_name: str = "gemma-3-27b-it"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY required")
        
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel(model_name)
        self.model_name = model_name
        logger.info(f"Gemini initialized: {model_name}")
    
    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 1000) -> str:
        """Generate text from prompt."""
        try:
            config = genai.types.GenerationConfig(
                temperature=temperature,
                max_output_tokens=max_tokens
            )
            response = self.model.generate_content(prompt, generation_config=config)
            return response.text
        except Exception as e:
            logger.error(f"Gemini generation failed: {e}")
            raise
