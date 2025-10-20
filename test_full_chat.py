"""
Full chat test with real database.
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

def test_full_chat():
    print("🧪 Testing full chat flow with real database...\n")
    
    api_key = os.getenv('GEMINI_API_KEY')
    llm = GeminiClient(api_key=api_key, model_name='gemma-3-27b-it')
    repo = DjangoCarRepository()
    agent = ChatAgent(llm_client=llm, car_repo=repo)
    
    # Test 1: Direct search request
    print("--- Test 1: Direct Toyota Camry search ---")
    response = agent.chat("I want a Toyota Camry", "test-1")
    print(f"Agent: {response.message[:200]}...")
    print(f"Has results: {response.has_results}")
    if response.total_count:
        print(f"Total found: {response.total_count}")
    if response.cars:
        print(f"Cars returned: {len(response.cars)}")
        print(f"First car: {response.cars[0]['car_make']} {response.cars[0]['model']} {response.cars[0]['year']}")
    
    print("\n--- Test 2: Just brand search ---")
    response = agent.chat("Show me Honda cars", "test-2")
    print(f"Agent: {response.message[:200]}...")
    print(f"Has results: {response.has_results}")
    if response.total_count:
        print(f"Total found: {response.total_count}")
    
    print("\n✅ Full chat test complete!")

if __name__ == "__main__":
    test_full_chat()
