"""
Quick test for chat endpoint.
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.api.llm_client import GeminiClient

def test_gemini():
    """Test Gemini client."""
    api_key = os.getenv('GEMINI_API_KEY')
    
    if not api_key:
        print("❌ GEMINI_API_KEY not set in environment")
        print("Please add it to your .env file")
        return False
    
    try:
        print("Testing Gemini client...")
        client = GeminiClient(api_key=api_key, model_name='gemma-3-27b-it')
        
        response = client.generate("Say 'Hello from Gemini!' in one sentence.", temperature=0.7, max_tokens=50)
        
        print(f"✅ Gemini works!")
        print(f"Response: {response}")
        return True
        
    except Exception as e:
        print(f"❌ Gemini test failed: {e}")
        return False

if __name__ == "__main__":
    test_gemini()
