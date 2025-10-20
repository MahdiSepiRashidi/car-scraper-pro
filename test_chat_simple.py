"""
Simple test for chat agent without database.
"""
import os
import django
from dotenv import load_dotenv

load_dotenv()

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'carscraperpro.settings.development')
django.setup()

# Mock the repository
class MockCarRepo:
    def find_all(self, query):
        """Return mock cars."""
        return [
            type('Car', (), {
                'id': 1,
                'car_make': 'Toyota',
                'model': 'Camry',
                'year': 2020,
                'price': type('Price', (), {'amount': 15000, 'currency': 'OMR'})(),
                'platform': 'dubizzle',
                'url': 'https://example.com/car1',
                'city': 'Muscat'
            })(),
            type('Car', (), {
                'id': 2,
                'car_make': 'Toyota',
                'model': 'Corolla',
                'year': 2021,
                'price': type('Price', (), {'amount': 12000, 'currency': 'OMR'})(),
                'platform': 'opensooq',
                'url': 'https://example.com/car2',
                'city': 'Salalah'
            })()
        ]

# Test the agent
from apps.api.llm_client import GeminiClient
from apps.api.chat_agent import ChatAgent

def test_chat():
    print("🧪 Testing chat agent...")
    
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("❌ GEMINI_API_KEY not set")
        return
    
    try:
        # Initialize
        llm = GeminiClient(api_key=api_key, model_name='gemma-3-27b-it')
        repo = MockCarRepo()
        agent = ChatAgent(llm_client=llm, car_repo=repo)
        
        # Test conversation
        print("\n--- Test 1: Greeting ---")
        response = agent.chat("Hi there!", "test-conv-1")
        print(f"Agent: {response.message}")
        print(f"Has results: {response.has_results}")
        
        print("\n--- Test 2: Car search ---")
        response = agent.chat("I want a Toyota Camry", "test-conv-2")
        print(f"Agent: {response.message}")
        print(f"Has results: {response.has_results}")
        if response.cars:
            print(f"Cars returned: {len(response.cars)}")
        
        print("\n✅ Chat agent works!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_chat()
