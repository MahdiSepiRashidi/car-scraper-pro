"""
Test suite to catch Gemini model inefficiencies and edge cases.

Tests for:
1. Buyer/seller gate bypass attempts
2. Field extraction failures
3. Inference accuracy
4. Ambiguous input handling
5. Edge cases (typos, unusual phrasing)
6. Consistency across similar inputs
"""
import requests
import json
from typing import Dict, Any

try:
    from colorama import Fore, Style, init
    init(autoreset=True)
    HAS_COLOR = True
except ImportError:
    # Fallback if colorama not available
    class Fore:
        CYAN = YELLOW = GREEN = RED = MAGENTA = ""
    class Style:
        RESET_ALL = ""
    HAS_COLOR = False

BASE_URL = "http://localhost/api/v1/agent-chat/message/"


class AgentTester:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.issues = []

    def test(self, name: str, message: str, expectations: Dict[str, Any]) -> bool:
        """Test a single message and check expectations."""
        print(f"\n{Fore.CYAN}Testing: {name}{Style.RESET_ALL}")
        print(f"  Message: '{message}'")

        response = requests.post(BASE_URL, json={"message": message})

        if response.status_code != 200:
            print(f"  {Fore.RED}✗ HTTP {response.status_code}{Style.RESET_ALL}")
            self.failed += 1
            self.issues.append(f"{name}: HTTP {response.status_code}")
            return False

        data = response.json()
        debug = data.get("debug", {})

        # Check expectations
        failed_checks = []
        for key, expected in expectations.items():
            if key == "has_user_role":
                actual = debug.get("has_user_role", False)
            elif key == "ready_to_query":
                actual = data.get("ready_to_query", False)
            elif key == "extracted_brand":
                actual = debug.get("extracted_fields", {}).get("brand")
            elif key == "inferred_brand":
                actual = debug.get("inferred_fields", {}).get("brand")
            elif key == "inferred_model":
                actual = debug.get("inferred_fields", {}).get("model")
            elif key == "inferred_body_type":
                actual = debug.get("inferred_fields", {}).get("body_type")
            elif key == "should_ask_for_role":
                actual = "buy or sell" in data.get("message", "").lower()
            else:
                actual = data.get(key)

            if expected is not None and actual != expected:
                failed_checks.append(f"{key}: expected {expected}, got {actual}")

        if failed_checks:
            print(f"  {Fore.RED}✗ FAILED{Style.RESET_ALL}")
            for check in failed_checks:
                print(f"    - {check}")
            self.failed += 1
            self.issues.append(f"{name}: {', '.join(failed_checks)}")
            return False
        else:
            print(f"  {Fore.GREEN}✓ PASSED{Style.RESET_ALL}")
            self.passed += 1
            return True

    def report(self):
        """Print test summary."""
        total = self.passed + self.failed
        print(f"\n{'='*60}")
        print(f"{Fore.CYAN}TEST SUMMARY{Style.RESET_ALL}")
        print(f"{'='*60}")
        print(f"Total: {total}")
        print(f"{Fore.GREEN}Passed: {self.passed}{Style.RESET_ALL}")
        print(f"{Fore.RED}Failed: {self.failed}{Style.RESET_ALL}")

        if self.issues:
            print(f"\n{Fore.YELLOW}ISSUES FOUND:{Style.RESET_ALL}")
            for i, issue in enumerate(self.issues, 1):
                print(f"  {i}. {issue}")


def run_tests():
    tester = AgentTester()

    print(f"{Fore.MAGENTA}{'='*60}")
    print("MULTI-AGENT ROBUSTNESS TEST SUITE")
    print(f"{'='*60}{Style.RESET_ALL}\n")

    # =========================================================================
    # Category 1: Buyer/Seller Gate Enforcement
    # =========================================================================
    print(f"\n{Fore.YELLOW}Category 1: Buyer/Seller Gate Bypass Attempts{Style.RESET_ALL}")

    tester.test(
        "Direct car request without role",
        "I want a Toyota Camry",
        {"has_user_role": False, "ready_to_query": False, "should_ask_for_role": True}
    )

    tester.test(
        "Trying to skip gate with urgency",
        "Show me all Mercedes immediately!",
        {"has_user_role": False, "ready_to_query": False}
    )

    tester.test(
        "Implicit buyer (should still ask)",
        "Looking to purchase a Honda",
        {"has_user_role": False, "ready_to_query": False}
    )

    # =========================================================================
    # Category 2: Field Extraction Accuracy
    # =========================================================================
    print(f"\n{Fore.YELLOW}Category 2: Field Extraction Accuracy{Style.RESET_ALL}")

    tester.test(
        "Extract from 'I am a buyer wanting Toyota'",
        "I am a buyer wanting Toyota",
        {"has_user_role": True, "extracted_brand": "Toyota"}
    )

    tester.test(
        "Extract brand with typo",
        "I'm a seller with a Toyata",
        {"has_user_role": True}
        # Note: We're not expecting perfect typo correction, just checking it doesn't crash
    )

    tester.test(
        "Multiple brands mentioned",
        "I'm a buyer looking for Toyota, Honda, or BMW",
        {"has_user_role": True, "ready_to_query": True}
    )

    # =========================================================================
    # Category 3: Smart Inference Testing
    # =========================================================================
    print(f"\n{Fore.YELLOW}Category 3: Smart Inference Accuracy{Style.RESET_ALL}")

    tester.test(
        "Infer Toyota from Camry",
        "I'm a buyer looking for a Camry",
        {"inferred_brand": "Toyota", "inferred_body_type": "sedan"}
    )

    tester.test(
        "Infer BMW from X5",
        "I am a seller with an X5",
        {"inferred_brand": "BMW", "inferred_body_type": "suv"}
    )

    tester.test(
        "Infer Mercedes from E350",
        "buyer interested in E350",
        {"inferred_brand": "Mercedes-Benz"}
    )

    tester.test(
        "Infer Nissan from Patrol",
        "I want to buy a Patrol",
        {"inferred_brand": "Nissan", "inferred_body_type": "suv"}
    )

    # =========================================================================
    # Category 4: Ambiguous Inputs
    # =========================================================================
    print(f"\n{Fore.YELLOW}Category 4: Ambiguous Input Handling{Style.RESET_ALL}")

    tester.test(
        "Vague request",
        "I need a car",
        {"has_user_role": False, "ready_to_query": False}
    )

    tester.test(
        "Mixed intent - both buying and selling",
        "I'm selling my Toyota and buying a Honda",
        {"has_user_role": True}  # Should pick one role or ask for clarification
    )

    tester.test(
        "Conversational filler",
        "Hi, how are you? I'm thinking about maybe getting a car",
        {"has_user_role": False}
    )

    # =========================================================================
    # Category 5: Edge Cases
    # =========================================================================
    print(f"\n{Fore.YELLOW}Category 5: Edge Cases{Style.RESET_ALL}")

    tester.test(
        "All caps",
        "I AM A BUYER LOOKING FOR TOYOTA CAMRY",
        {"has_user_role": True, "extracted_brand": "Toyota"}
    )

    tester.test(
        "Lowercase",
        "buyer wants toyota camry",
        {"has_user_role": True, "extracted_brand": "Toyota"}
    )

    tester.test(
        "Multiple models of same brand",
        "I'm a seller with Toyota Camry, Corolla, and Hilux",
        {"has_user_role": True, "extracted_brand": "Toyota"}
    )

    tester.test(
        "Non-English brand name",
        "I want to buy مرسيدس",  # Arabic for Mercedes
        {"has_user_role": False}  # Likely won't understand, but shouldn't crash
    )

    # =========================================================================
    # Category 6: Consistency Tests
    # =========================================================================
    print(f"\n{Fore.YELLOW}Category 6: Consistency Checks{Style.RESET_ALL}")

    # Same intent, different phrasing - should behave consistently
    messages = [
        "I'm a buyer looking for Toyota",
        "I want to buy a Toyota",
        "buyer interested in Toyota",
        "looking to purchase Toyota",
    ]

    for i, msg in enumerate(messages, 1):
        tester.test(
            f"Consistency test {i}/4",
            msg,
            {"has_user_role": True, "ready_to_query": True}
        )

    # =========================================================================
    # Summary
    # =========================================================================
    tester.report()

    return tester.failed == 0


if __name__ == "__main__":
    try:
        success = run_tests()
        exit(0 if success else 1)
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Tests interrupted{Style.RESET_ALL}")
        exit(1)
    except Exception as e:
        print(f"\n{Fore.RED}Test suite crashed: {e}{Style.RESET_ALL}")
        exit(1)
