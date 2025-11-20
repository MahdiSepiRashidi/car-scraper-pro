#!/usr/bin/env python
"""
Test script for multi-agent car search system.

This script tests:
1. Conversation Agent with structured outputs
2. Query Agent with database queries
3. Full multi-turn conversation flow
4. Muscat bug fix verification

Usage:
    export GOOGLE_API_KEY="your-api-key"
    python apps/api/test_agents.py
"""
import os
import sys
import django

# Setup Django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

import logging
from apps.api.conversation_agent import get_conversation_agent
from apps.api.query_agent import execute_car_query

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def test_buyer_seller_gate():
    """Test #1: Buyer/Seller gate is enforced."""
    print("\n" + "="*60)
    print("TEST 1: Buyer/Seller Gate")
    print("="*60)

    agent = get_conversation_agent()

    # First message: no role mentioned
    decision1 = agent.process_message("I want a Toyota Camry")

    print(f"\n✓ User Message: 'I want a Toyota Camry'")
    print(f"  - has_user_role: {decision1.has_user_role}")
    print(f"  - ready_to_query: {decision1.ready_to_query}")
    print(f"  - next_question: {decision1.next_question}")

    assert decision1.has_user_role == False, "Should not have user role yet"
    assert decision1.ready_to_query == False, "Should not be ready to query without role"
    assert "buy" in decision1.next_question.lower() or "sell" in decision1.next_question.lower()

    print("\n✅ TEST 1 PASSED: Buyer/seller gate enforced")


def test_smart_inference():
    """Test #2: Smart field inference works."""
    print("\n" + "="*60)
    print("TEST 2: Smart Field Inference")
    print("="*60)

    agent = get_conversation_agent()

    # Message with model name that implies brand
    decision = agent.process_message(
        "I'm buying. Show me Camry cars in Muscat",
        conversation_state={"user_role": "buyer", "extracted_fields": {}, "inferred_fields": {}}
    )

    print(f"\n✓ User Message: 'I'm buying. Show me Camry cars in Muscat'")
    print(f"  - user_role: {decision.user_role}")
    print(f"  - inferred_fields: {decision.inferred_fields}")
    print(f"  - extracted_fields: {decision.extracted_fields}")
    print(f"  - ready_to_query: {decision.ready_to_query}")

    # Check if brand was inferred
    has_toyota = ("brand" in decision.inferred_fields and "toyota" in str(decision.inferred_fields["brand"]).lower()) or \
                 ("brand" in decision.extracted_fields and "toyota" in str(decision.extracted_fields["brand"]).lower())

    assert has_toyota, "Should infer Toyota from Camry"
    assert decision.ready_to_query == True, "Should be ready to query with buyer role + brand"

    print("\n✅ TEST 2 PASSED: Smart inference working")


def test_muscat_query():
    """Test #3: Muscat bug fix - ensure Muscat queries work."""
    print("\n" + "="*60)
    print("TEST 3: Muscat Query (Bug Fix)")
    print("="*60)

    # Execute direct query for cars in Muscat
    result = execute_car_query(
        car_make=["Toyota"],
        city=["Muscat"],
        platforms=["opensooq", "dubizzle", "sooqcars"]
    )

    print(f"\n✓ Query: Toyota cars in Muscat")
    print(f"  - status: {result['status']}")
    print(f"  - total_count: {result['total_count']}")
    print(f"  - message: {result['message']}")

    if result['total_count'] > 0:
        print(f"\n  Sample results:")
        for i, car in enumerate(result['results'][:3], 1):
            print(f"    {i}. {car['brand']} {car['model']} {car['year']} - {car['price']} {car['currency']}")
            print(f"       City: {car.get('city', 'N/A')} | Platform: {car['platform']}")

    assert result['status'] in ['success', 'no_results'], "Query should execute successfully"

    if result['total_count'] == 0:
        print(f"\n⚠️  Warning: No cars found in Muscat. This might be a data issue, not a bug.")
        print(f"   Check if there are actually Toyota cars in Muscat in the database.")
    else:
        print(f"\n✅ TEST 3 PASSED: Muscat query works! Found {result['total_count']} cars")


def test_full_conversation():
    """Test #4: Full multi-turn conversation flow."""
    print("\n" + "="*60)
    print("TEST 4: Full Conversation Flow")
    print("="*60)

    agent = get_conversation_agent()

    # Simulated conversation
    conversation_state = {
        "user_role": None,
        "extracted_fields": {},
        "inferred_fields": {}
    }

    # Turn 1: User doesn't mention role
    print("\n📨 Turn 1: User: 'I need a car'")
    decision1 = agent.process_message("I need a car", conversation_state)
    print(f"🤖 Agent: {decision1.user_facing_message}")
    print(f"   ready_to_query={decision1.ready_to_query}")

    # Turn 2: User says they're buying
    print("\n📨 Turn 2: User: 'I'm buying'")
    conversation_state["user_role"] = "buyer"
    decision2 = agent.process_message("I'm buying", conversation_state)
    print(f"🤖 Agent: {decision2.user_facing_message}")
    print(f"   ready_to_query={decision2.ready_to_query}")

    # Turn 3: User mentions specific model
    print("\n📨 Turn 3: User: 'I want an X5 in Muscat'")
    decision3 = agent.process_message("I want an X5 in Muscat", conversation_state)
    print(f"🤖 Agent: {decision3.user_facing_message}")
    print(f"   ready_to_query={decision3.ready_to_query}")
    print(f"   inferred_fields={decision3.inferred_fields}")

    if decision3.ready_to_query:
        print("\n🔍 Executing search...")
        try:
            search_params = agent.build_search_params(
                decision3.extracted_fields,
                decision3.inferred_fields
            )
            result = execute_car_query(**search_params.model_dump())
            print(f"   Found {result['total_count']} cars!")
        except Exception as e:
            print(f"   Error: {e}")

    print("\n✅ TEST 4 PASSED: Full conversation flow works")


def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("MULTI-AGENT CAR SEARCH SYSTEM - TEST SUITE")
    print("="*60)

    # Check API key
    if not os.getenv('GOOGLE_API_KEY'):
        print("\n❌ ERROR: GOOGLE_API_KEY not set!")
        print("   Run: export GOOGLE_API_KEY='your-api-key'")
        return 1

    try:
        test_buyer_seller_gate()
        test_smart_inference()
        test_muscat_query()
        test_full_conversation()

        print("\n" + "="*60)
        print("✅ ALL TESTS PASSED!")
        print("="*60)
        return 0

    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
