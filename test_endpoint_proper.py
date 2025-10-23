"""
Proper endpoint test with actual queries.
"""
import requests
import json

BASE_URL = "http://localhost:8000/api"

def test_health():
    """Test health endpoint."""
    print("\n=== Testing Health Endpoint ===")
    response = requests.get(f"{BASE_URL}/chat/health/")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    assert response.status_code == 200
    assert response.json()['status'] == 'healthy'
    print("✅ Health check passed")

def test_chat_with_search(conversation_id=None):
    """Test chat with actual car search."""
    print("\n=== Testing Chat with Search ===")
    
    payload = {
        "message": "Show me Mercedes cars under 5000 OMR"
    }
    if conversation_id:
        payload["conversation_id"] = conversation_id
    
    print(f"Request: {json.dumps(payload, indent=2)}")
    
    response = requests.post(
        f"{BASE_URL}/chat/message/",
        json=payload,
        headers={"Content-Type": "application/json"}
    )
    
    print(f"\nStatus: {response.status_code}")
    data = response.json()
    
    print(f"\nConversation ID: {data.get('conversation_id')}")
    print(f"Has Results: {data.get('has_results')}")
    print(f"Total Count: {data.get('total_count')}")
    print(f"\nAgent Message:\n{data.get('message')}")
    
    if data.get('cars'):
        print(f"\nCars returned: {len(data['cars'])}")
        for i, car in enumerate(data['cars'][:3], 1):
            print(f"  {i}. {car.get('brand')} {car.get('model')} ({car.get('year')}) - {car.get('price')} OMR")
    
    assert response.status_code == 200
    print("\n✅ Chat search test passed")
    
    return data.get('conversation_id')

def test_conversation_context():
    """Test conversation maintains context."""
    print("\n=== Testing Conversation Context ===")
    
    # First message
    conv_id = test_chat_with_search()
    
    # Follow-up message using same conversation_id
    print("\n--- Follow-up message ---")
    payload = {
        "message": "Show me only 2015 models",
        "conversation_id": conv_id
    }
    
    response = requests.post(
        f"{BASE_URL}/chat/message/",
        json=payload,
        headers={"Content-Type": "application/json"}
    )
    
    data = response.json()
    print(f"Status: {response.status_code}")
    print(f"Same conversation ID: {data.get('conversation_id') == conv_id}")
    print(f"\nAgent Message:\n{data.get('message')}")
    
    assert response.status_code == 200
    assert data.get('conversation_id') == conv_id
    print("\n✅ Conversation context test passed")

def test_different_hosts():
    """Test endpoint accessibility from different hosts."""
    print("\n=== Testing Different Hosts ===")
    
    hosts = [
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://0.0.0.0:8000"
    ]
    
    for host in hosts:
        try:
            response = requests.get(f"{host}/api/chat/health/", timeout=2)
            print(f"✅ {host} - Status: {response.status_code}")
        except Exception as e:
            print(f"❌ {host} - Error: {e}")

if __name__ == "__main__":
    try:
        test_health()
        test_chat_with_search()
        test_conversation_context()
        test_different_hosts()
        
        print("\n" + "="*50)
        print("🎉 ALL TESTS PASSED!")
        print("="*50)
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
