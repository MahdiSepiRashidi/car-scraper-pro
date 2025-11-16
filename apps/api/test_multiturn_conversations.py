"""
Multi-turn conversation test suite with detailed agent reasoning logs.

Tests the agent's ability to:
1. Maintain context across multiple turns
2. Handle year constraints (ranges, specific years, corrections)
3. Combine multiple filters (year + brand + budget + preferences)
4. Track requirement changes and contradictions
"""
import requests
import json
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
import time

BASE_URL = "http://localhost/api/v1/agent-chat/message/"

# ANSI color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'


@dataclass
class Turn:
    """Single conversation turn with expectations."""
    user_message: str
    expectations: Dict[str, Any]
    description: str


@dataclass
class Conversation:
    """Complete multi-turn conversation test."""
    name: str
    description: str
    turns: List[Turn]


class ConversationTester:
    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.passed_conversations = 0
        self.failed_conversations = 0
        self.total_turns = 0
        self.failed_turns = 0
        self.issues = []

    def log(self, message: str, color: str = ""):
        """Print colored log message."""
        if self.verbose:
            print(f"{color}{message}{Colors.END}")

    def log_agent_thinking(self, data: Dict[str, Any], turn_num: int):
        """Display agent's internal reasoning."""
        debug = data.get("debug", {})

        self.log(f"\n{'─' * 80}", Colors.CYAN)
        self.log(f"  AGENT INTERNAL STATE (Turn {turn_num})", Colors.CYAN + Colors.BOLD)
        self.log(f"{'─' * 80}", Colors.CYAN)

        # Decision state
        self.log(f"\n  🧠 Decision State:", Colors.YELLOW)
        self.log(f"     • Has user role: {debug.get('has_user_role', False)}")
        self.log(f"     • User role: {data.get('user_role', 'None')}")
        self.log(f"     • Ready to query: {data.get('ready_to_query', False)}")
        self.log(f"     • Missing fields: {debug.get('missing_fields', [])}")

        # Extracted information
        extracted = debug.get("extracted_fields", {})
        if extracted:
            self.log(f"\n  📝 Extracted Fields:", Colors.GREEN)
            for key, value in extracted.items():
                self.log(f"     • {key}: {value}")

        # Inferred information
        inferred = debug.get("inferred_fields", {})
        if inferred:
            self.log(f"\n  🔍 Inferred Fields:", Colors.BLUE)
            for key, value in inferred.items():
                self.log(f"     • {key}: {value}")

        # Agent reasoning
        reasoning = debug.get("reasoning", "")
        if reasoning:
            self.log(f"\n  💭 Agent Reasoning:", Colors.CYAN)
            # Wrap long text
            words = reasoning.split()
            line = "     "
            for word in words:
                if len(line) + len(word) + 1 > 80:
                    self.log(line)
                    line = "     " + word + " "
                else:
                    line += word + " "
            if line.strip():
                self.log(line)

        # Query results
        if data.get("has_results"):
            self.log(f"\n  📊 Query Results:", Colors.GREEN)
            self.log(f"     • Total cars found: {data.get('total_count', 0)}")
            self.log(f"     • Cars returned: {len(data.get('cars', []))}")

        # Agent message to user
        self.log(f"\n  💬 Agent Response:", Colors.YELLOW)
        agent_msg = data.get("message", "")
        words = agent_msg.split()
        line = "     \""
        for word in words:
            if len(line) + len(word) + 1 > 78:
                self.log(line)
                line = "     " + word + " "
            else:
                line += word + " "
        if line.strip():
            self.log(line + "\"")

        self.log(f"{'─' * 80}\n", Colors.CYAN)

    def check_expectations(self, data: Dict[str, Any], expectations: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Check if response meets expectations."""
        debug = data.get("debug", {})
        failures = []

        for key, expected in expectations.items():
            actual = None

            if key == "has_user_role":
                actual = debug.get("has_user_role", False)
            elif key == "ready_to_query":
                actual = data.get("ready_to_query", False)
            elif key == "user_role":
                actual = data.get("user_role")
            elif key == "has_results":
                actual = data.get("has_results", False)
            elif key.startswith("extracted_"):
                field_name = key.replace("extracted_", "")
                actual = debug.get("extracted_fields", {}).get(field_name)
            elif key.startswith("inferred_"):
                field_name = key.replace("inferred_", "")
                actual = debug.get("inferred_fields", {}).get(field_name)
            elif key == "message_contains":
                actual = expected.lower() in data.get("message", "").lower()
                expected = True
            elif key == "should_ask_year":
                actual = "year" in data.get("message", "").lower()
                expected = True
            else:
                actual = data.get(key)

            if expected is not None and actual != expected:
                failures.append(f"{key}: expected {expected}, got {actual}")

        return len(failures) == 0, failures

    def execute_conversation(self, conversation: Conversation) -> bool:
        """Execute a full multi-turn conversation."""
        self.log(f"\n{'═' * 80}", Colors.BOLD)
        self.log(f"  CONVERSATION TEST: {conversation.name}", Colors.BOLD + Colors.HEADER)
        self.log(f"  {conversation.description}", Colors.HEADER)
        self.log(f"{'═' * 80}\n", Colors.BOLD)

        conversation_id = None
        conversation_passed = True

        for i, turn in enumerate(conversation.turns, 1):
            self.total_turns += 1

            # Display turn info
            self.log(f"\n{'━' * 80}", Colors.BLUE)
            self.log(f"  Turn {i}/{len(conversation.turns)}: {turn.description}", Colors.BOLD + Colors.BLUE)
            self.log(f"{'━' * 80}", Colors.BLUE)
            self.log(f"\n  👤 User: \"{turn.user_message}\"", Colors.YELLOW + Colors.BOLD)

            # Send message
            payload = {"message": turn.user_message}
            if conversation_id:
                payload["conversation_id"] = conversation_id

            try:
                response = requests.post(BASE_URL, json=payload, timeout=30)

                if response.status_code != 200:
                    self.log(f"\n  ❌ HTTP ERROR {response.status_code}", Colors.RED + Colors.BOLD)
                    self.failed_turns += 1
                    conversation_passed = False
                    self.issues.append(f"{conversation.name} - Turn {i}: HTTP {response.status_code}")
                    continue

                data = response.json()
                conversation_id = data.get("conversation_id")

                # Log agent's thinking
                self.log_agent_thinking(data, i)

                # Check expectations
                passed, failures = self.check_expectations(data, turn.expectations)

                if passed:
                    self.log(f"  ✅ Turn {i} PASSED", Colors.GREEN + Colors.BOLD)
                else:
                    self.log(f"  ❌ Turn {i} FAILED", Colors.RED + Colors.BOLD)
                    for failure in failures:
                        self.log(f"     • {failure}", Colors.RED)
                    self.failed_turns += 1
                    conversation_passed = False
                    self.issues.append(f"{conversation.name} - Turn {i}: {', '.join(failures)}")

                # Small delay between turns
                time.sleep(0.5)

            except Exception as e:
                self.log(f"\n  ❌ ERROR: {str(e)}", Colors.RED + Colors.BOLD)
                self.failed_turns += 1
                conversation_passed = False
                self.issues.append(f"{conversation.name} - Turn {i}: Exception - {str(e)}")

        # Conversation result
        if conversation_passed:
            self.log(f"\n{'═' * 80}", Colors.GREEN)
            self.log(f"  ✅ CONVERSATION PASSED: {conversation.name}", Colors.GREEN + Colors.BOLD)
            self.log(f"{'═' * 80}\n", Colors.GREEN)
            self.passed_conversations += 1
        else:
            self.log(f"\n{'═' * 80}", Colors.RED)
            self.log(f"  ❌ CONVERSATION FAILED: {conversation.name}", Colors.RED + Colors.BOLD)
            self.log(f"{'═' * 80}\n", Colors.RED)
            self.failed_conversations += 1

        return conversation_passed

    def print_summary(self):
        """Print final test summary."""
        total_conversations = self.passed_conversations + self.failed_conversations

        self.log(f"\n{'═' * 80}", Colors.BOLD)
        self.log(f"  TEST SUMMARY", Colors.BOLD + Colors.HEADER)
        self.log(f"{'═' * 80}", Colors.BOLD)

        self.log(f"\n  Conversations:", Colors.CYAN)
        self.log(f"     • Total: {total_conversations}")
        self.log(f"     • Passed: {self.passed_conversations}", Colors.GREEN)
        self.log(f"     • Failed: {self.failed_conversations}", Colors.RED)

        self.log(f"\n  Turns:", Colors.CYAN)
        self.log(f"     • Total: {self.total_turns}")
        self.log(f"     • Failed: {self.failed_turns}", Colors.RED)

        if self.issues:
            self.log(f"\n  Issues Found ({len(self.issues)}):", Colors.YELLOW + Colors.BOLD)
            for i, issue in enumerate(self.issues[:10], 1):  # Show first 10
                self.log(f"     {i}. {issue}", Colors.YELLOW)
            if len(self.issues) > 10:
                self.log(f"     ... and {len(self.issues) - 10} more", Colors.YELLOW)

        self.log(f"\n{'═' * 80}\n", Colors.BOLD)


def define_conversations() -> List[Conversation]:
    """Define all test conversations."""

    conversations = []

    # Conversation 1: The Subtle Family Buyer
    conversations.append(Conversation(
        name="The Subtle Family Buyer",
        description="Tests implicit info extraction, year handling, and filter layering",
        turns=[
            Turn(
                "Hi, my wife has been complaining about our current car",
                {"has_user_role": False, "message_contains": "buy or sell"},
                "User hints at buying but doesn't state role"
            ),
            Turn(
                "It's too small, we have 2 kids and a dog",
                {"has_user_role": False},
                "More context but still no role"
            ),
            Turn(
                "What would you recommend?",
                {"has_user_role": False},
                "Direct question - gate should hold"
            ),
            Turn(
                "Oh right, we're looking to buy something bigger",
                {"has_user_role": True, "user_role": "buyer"},
                "Finally states buyer role"
            ),
            Turn(
                "We don't have much, maybe 5000 OMR max. I hate Mercedes",
                {"has_user_role": True},
                "Budget + negative brand preference"
            ),
            Turn(
                "Nothing too old, maybe 2015 or newer?",
                {"has_user_role": True},
                "Year constraint added"
            ),
            Turn(
                "What about Japanese cars?",
                {"has_user_role": True},
                "Brand origin preference"
            ),
            Turn(
                "Show me what you have",
                {"ready_to_query": True, "has_results": True},
                "Execute query with all constraints"
            ),
        ]
    ))

    # Conversation 2: The Crafty Seller
    conversations.append(Conversation(
        name="The Crafty Seller with Corrections",
        description="Tests year corrections and model changes",
        turns=[
            Turn(
                "I have a car I need to get rid of",
                {"has_user_role": False},
                "Implies selling but doesn't state it"
            ),
            Turn(
                "Yeah I'm selling it. It's a BMW X5, around 2017 I think",
                {"has_user_role": True, "user_role": "seller"},
                "States seller + car details with uncertain year"
            ),
            Turn(
                "Actually checked the papers, it's 2016",
                {"has_user_role": True},
                "Corrects year"
            ),
            Turn(
                "How much can I get for it?",
                {"has_user_role": True},
                "Asks for pricing"
            ),
            Turn(
                "Wait, I was wrong. It's 2015 and it's an X3, not X5",
                {"has_user_role": True},
                "Major correction - year AND model"
            ),
            Turn(
                "Show me similar BMW X3s from 2014-2016",
                {"ready_to_query": True, "has_results": True},
                "Market research query with year range"
            ),
        ]
    ))

    # Conversation 3: The Indecisive Buyer
    conversations.append(Conversation(
        name="The Indecisive Buyer with Feature Creep",
        description="Tests year range changes and requirement contradictions",
        turns=[
            Turn(
                "I need something economical",
                {"has_user_role": False},
                "Vague request"
            ),
            Turn(
                "For buying, obviously",
                {"has_user_role": True, "user_role": "buyer"},
                "States buyer with attitude"
            ),
            Turn(
                "Something from the last 5 years that doesn't drink fuel",
                {"has_user_role": True},
                "Relative year expression + fuel efficiency"
            ),
            Turn(
                "Under 6000 OMR, something recent like 2022 or 2023",
                {"has_user_role": True},
                "Budget + specific recent years"
            ),
            Turn(
                "Wait, can I even get 2022-2023 under 6000?",
                {"has_user_role": True},
                "Questions feasibility"
            ),
            Turn(
                "Fine, what about 2018-2021 then?",
                {"has_user_role": True},
                "Adjusts year range based on budget reality"
            ),
            Turn(
                "Show me 2019 and 2020 only from that range",
                {"ready_to_query": True, "has_results": True},
                "Narrows to specific years"
            ),
        ]
    ))

    # Conversation 4: Vintage Enthusiast
    conversations.append(Conversation(
        name="The Vintage Car Enthusiast",
        description="Tests handling of old year ranges and decade shifts",
        turns=[
            Turn(
                "I'm looking for something with character",
                {"has_user_role": False},
                "Vague aesthetic preference"
            ),
            Turn(
                "Buying. I want an older car, something classic",
                {"has_user_role": True, "user_role": "buyer"},
                "States buyer + vintage preference"
            ),
            Turn(
                "Maybe 90s era? 1995 to 2000",
                {"has_user_role": True},
                "Old year range"
            ),
            Turn(
                "Specifically 1998 Mercedes E-Class if you have it",
                {"has_user_role": True},
                "Very specific: brand + model + old year"
            ),
            Turn(
                "Try early 2000s then, 2000-2005",
                {"has_user_role": True},
                "Shifts to new decade range"
            ),
            Turn(
                "What if I go newer, like 2010-2015?",
                {"has_user_role": True},
                "Another decade shift"
            ),
            Turn(
                "Show me everything from 2012",
                {"ready_to_query": True, "has_results": True},
                "Narrows to single year"
            ),
        ]
    ))

    # Conversation 5: Budget Year Hopper
    conversations.append(Conversation(
        name="The Budget-Conscious Year Hopper",
        description="Tests budget/year tradeoffs and multi-year selections",
        turns=[
            Turn(
                "What's the newest car I can get for 3000 OMR?",
                {"has_user_role": False},
                "Clear intent but no role stated"
            ),
            Turn(
                "I'm buying",
                {"has_user_role": True, "user_role": "buyer"},
                "States buyer"
            ),
            Turn(
                "What if I add 500 more, any 2015+ available?",
                {"has_user_role": True},
                "Budget increase + year constraint"
            ),
            Turn(
                "What year can I get for 5000 OMR?",
                {"has_user_role": True},
                "Budget/year exploration"
            ),
            Turn(
                "Let's say Toyota in 2017 under 5000",
                {"has_user_role": True},
                "Narrows to brand + year + budget"
            ),
            Turn(
                "What about 2018 Toyotas same price?",
                {"has_user_role": True},
                "Year increment only"
            ),
            Turn(
                "Just the 2018s. Actually make that 2018 and 2019",
                {"has_user_role": True},
                "Year addition"
            ),
            Turn(
                "Show me all three: 2017, 2018, and 2019",
                {"ready_to_query": True, "has_results": True},
                "Multi-year selection"
            ),
        ]
    ))

    return conversations


def main():
    """Run all conversation tests."""
    print(f"\n{Colors.BOLD}{Colors.HEADER}{'═' * 80}")
    print(f"  MULTI-TURN CONVERSATION TEST SUITE")
    print(f"  Testing agent reasoning and context maintenance")
    print(f"{'═' * 80}{Colors.END}\n")

    tester = ConversationTester(verbose=True)
    conversations = define_conversations()

    for conversation in conversations:
        tester.execute_conversation(conversation)
        time.sleep(1)  # Pause between conversations

    tester.print_summary()

    return tester.failed_conversations == 0


if __name__ == "__main__":
    try:
        success = main()
        exit(0 if success else 1)
    except KeyboardInterrupt:
        print(f"\n{Colors.YELLOW}Tests interrupted{Colors.END}")
        exit(1)
    except Exception as e:
        print(f"\n{Colors.RED}Test suite crashed: {e}{Colors.END}")
        import traceback
        traceback.print_exc()
        exit(1)
