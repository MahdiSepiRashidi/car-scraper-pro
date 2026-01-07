"""
OpenRouter LLM client for chat agent.
"""
import logging
import os
import requests

logger = logging.getLogger(__name__)


class LLMClient:
    """OpenRouter API wrapper."""
    
    def __init__(self, api_key: str = None, model_name: str = None):
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY required")
        
        self.model_name = model_name or os.getenv("OPENROUTER_MODEL", "nex-agi/deepseek-v3.1-nex-n1:free")
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        logger.info(f"OpenRouter initialized: {self.model_name}")
    
    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 1000) -> str:
        """Generate text from prompt with retry."""
        import time
        last_error = None
        for attempt in range(3):
            try:
                response = requests.post(
                    url=self.base_url,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://boomdeal.net",
                        "X-Title": "BoomDeal",
                    },
                    json={
                        "model": self.model_name,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    },
                    timeout=60
                )
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"]
            except Exception as e:
                last_error = e
                logger.warning(f"OpenRouter attempt {attempt+1} failed: {e}")
                if attempt < 2:
                    time.sleep(2)
        logger.error(f"OpenRouter generation failed after 3 attempts: {last_error}")
        raise last_error


# Alias for backward compatibility
GeminiClient = LLMClient
