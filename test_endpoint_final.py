"""
Final comprehensive endpoint test.
"""
import requests
import json

BASE_URL = "http://localhost:8000/api"

def pretty_print(title, data):
    """Pretty print test results."""
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)
    print(json.dumps(data, indent=2, ensure_ascii=False))

def test_1_health():
    """Test 1: Health check."""
    print("\n🔍 TEST 1: Health Check")
    response = requests.get(f"{BASE_URL}/chat/health/")
    data = response.json()
    
    assert response.status_code == 200
    assert data['status'] == 'healthy'
    assert data['available'] == True
    
    print(f"✅ Status: {data['status']}")
    print(f"✅ Model: {data['model']}")
    return True

def test_2_direct_search():
    """Test 2: Direct search query."""
    print("\n🔍 TEST 2: Direct Search Query")
    
    payload = {"message": "Search for Mercedes under 5000 OMR"}
    response = requests.post(f"{BASE_URL}/chat/message/", json=payload)
    data = response.json()
    
    assert response.status_code == 200
    
    print(f"✅ Conversation ID: {data['conversation_id']}")
    print(f"✅ Has Results: {data['has_results']}")
    print(f"✅ Total Count: {data['total_count']}")
    print(f"\nAgent Response:\n{data['message'][:200]}...")
    
    if data.get('cars'):
        print(f"\n✅ Cars returned: {len(data['cars'])}")
        for i, car in enumerate(data['cars'][:3], 1):
            print(f"   {i}. {car['car_make']} {car['model']} ({car['year']}) - {car['price']['amount']} {car['price']['currency']}")
    
    return data['conversation_id']

def test_3_conversation_flow():
    """Test 3: Multi-turn conversation."""
    print("\n🔍 TEST 3: Multi-turn Conversation")
    
    # Turn 1
    print("\n--- Turn 1: Initial query ---")
    payload1 = {"message": "I need a Toyota"}
    response1 = requests.post(f"{BASE_URL}/chat/message/", json=payload1)
    data1 = response1.json()
    conv_id = data1['conversation_id']
    
    print(f"Agent: {data1['message'][:150]}...")
    print(f"Total found: {data1.get('total_count', 'N/A')}")
    
    # Turn 2
    print("\n--- Turn 2: Refine search ---")
    payload2 = {"message": "Camry 2015", "conversation_id": conv_id}
    response2 = requests.post(f"{BASE_URL}/chat/message/", json=payload2)
    data2 = response2.json()
    
    assert data2['conversation_id'] == conv_id
    print(f"Agent: {data2['message'][:150]}...")
    print(f"Total found: {data2.get('total_count', 'N/A')}")
    
    return True

def test_4_different_brands():
    """Test 4: Different brand searches."""
    print("\n🔍 TEST 4: Different Brand Searches")
    
    brands = ["Toyota", "Nissan", "BMW"]
    
    for brand in brands:
        payload = {"message": f"Search for {brand}"}
        response = requests.post(f"{BASE_URL}/chat/message/", json=payload)
        data = response.json()
        
        count = data.get('total_count', 0)
        print(f"✅ {brand}: {count} cars found")
        
        assert response.status_code == 200
    
    return True

def test_5_host_accessibility():
    """Test 5: Different host accessibility."""
    print("\n🔍 TEST 5: Host Accessibility")
    
    hosts = [
        ("localhost", "http://localhost:8000"),
        ("127.0.0.1", "http://127.0.0.1:8000"),
        ("0.0.0.0", "http://0.0.0.0:8000")
    ]
    
    for name, host in hosts:
        try:
            response = requests.get(f"{host}/api/chat/health/", timeout=2)
            if response.status_code == 200:
                print(f"✅ {name:12} - Accessible")
            else:
                print(f"⚠️  {name:12} - Status {response.status_code}")
        except Exception as e:
            print(f"❌ {name:12} - {str(e)[:50]}")
    
    return True

def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("  CHAT ENDPOINT COMPREHENSIVE TEST SUITE")
    print("="*60)
    
    tests = [
        ("Health Check", test_1_health),
        ("Direct Search", test_2_direct_search),
        ("Conversation Flow", test_3_conversation_flow),
        ("Brand Searches", test_4_different_brands),
        ("Host Accessibility", test_5_host_accessibility)
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            test_func()
            passed += 1
        except Exception as e:
            failed += 1
            print(f"\n❌ {name} FAILED: {e}")
            import traceback
            traceback.print_exc()
    
    # Summary
    print("\n" + "="*60)
    print("  TEST SUMMARY")
    print("="*60)
    print(f"✅ Passed: {passed}/{len(tests)}")
    print(f"❌ Failed: {failed}/{len(tests)}")
    
    if failed == 0:
        print("\n🎉 ALL TESTS PASSED! Endpoint is ready for FE integration.")
    else:
        print(f"\n⚠️  {failed} test(s) failed. Check logs above.")
    
    print("="*60)

if __name__ == "__main__":
    main()
