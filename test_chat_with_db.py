"""
Test chat agent with real database.
"""
import os
import django
from dotenv import load_dotenv

load_dotenv()

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

from apps.api.llm_client import GeminiClient
from apps.api.chat_agent import ChatAgent
from apps.api.car_repository import DjangoCarRepository

def test_chat_with_db():
    print("🧪 Testing chat agent with database...")
    
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("❌ GEMINI_API_KEY not set")
        return
    
    try:
        # Initialize with real repo
        llm = GeminiClient(api_key=api_key, model_name='gemma-3-27b-it')
        repo = DjangoCarRepository()
        agent = ChatAgent(llm_client=llm, car_repo=repo)
        
        print("\n--- Test: Car search with real DB ---")
        response = agent.chat("I want a Toyota", "test-conv-db")
        print(f"Agent: {response.message}")
        print(f"Has results: {response.has_results}")
        if response.total_count:
            print(f"Total cars found: {response.total_count}")
        if response.cars:
            print(f"Cars returned: {len(response.cars)}")
            print(f"First car: {response.cars[0]}")
        
        print("\n✅ Chat agent with DB works!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_chat_with_db()
