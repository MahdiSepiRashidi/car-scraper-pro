"""
Conversational car search agent.
"""
import logging
from typing import Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class AgentResponse(BaseModel):
    message: str
    conversation_id: str
    has_results: bool = False
    cars: Optional[list] = None
    total_count: Optional[int] = None


class ChatAgent:
    """Simple conversational agent for car search."""
    
    SYSTEM_PROMPT = """You are a car search agent. Your ONLY job is to output [SEARCH: ...] commands.

MANDATORY RULES - NO EXCEPTIONS:
1. If user mentions ANY car brand → Output [SEARCH: car_make=Brand, platforms=all]
2. If user adds model/year/type → Output [SEARCH: ...] with ALL accumulated details
3. NEVER just chat - ALWAYS search when you have brand info
4. Look at "Extracted so far" in context to include previous details

EXAMPLES:
User: "Toyota"
You: "[SEARCH: car_make=Toyota, platforms=all]"

User: "I want a Honda"
You: "[SEARCH: car_make=Honda, platforms=all]"

Context: Extracted so far: car_make=Toyota
User: "SUV"
You: "[SEARCH: car_make=Toyota, body_type=SUV, platforms=all]"

Context: Extracted so far: car_make=Toyota, model=Camry
User: "2020"
You: "[SEARCH: car_make=Toyota, model=Camry, year=2020, platforms=all]"

User: "Show me Mercedes"
You: "[SEARCH: car_make=Mercedes, platforms=all]"

User: "family car" (no brand mentioned)
You: "Which brand? Toyota, Honda, and Nissan are great for families."

Context: {context}
User: {message}

Output [SEARCH: ...] or ask for brand:"""

    def __init__(self, llm_client, car_repo):
        self.llm = llm_client
        self.repo = car_repo
        self.conversations = {}
        
    def chat(self, message: str, conversation_id: str) -> AgentResponse:
        """Process user message."""
        if conversation_id not in self.conversations:
            self.conversations[conversation_id] = {"messages": [], "extracted": {}}
        
        conv = self.conversations[conversation_id]
        conv["messages"].append({"role": "user", "content": message})
        
        # Generate response
        context = self._format_context(conv)
        prompt = self.SYSTEM_PROMPT.format(context=context, message=message)
        
        logger.info(f"Chat prompt context: {context[:200]}")
        logger.info(f"User message: {message}")
        
        agent_message = self.llm.generate(prompt, temperature=0.3, max_tokens=300)
        
        logger.info(f"Agent response: {agent_message[:200]}")
        
        # Check for search
        if "[SEARCH:" in agent_message:
            logger.info("Search command detected, executing search")
            return self._handle_search(agent_message, conversation_id, conv)
        else:
            logger.warning(f"No search command in response for message: {message}")
        
        conv["messages"].append({"role": "agent", "content": agent_message})
        return AgentResponse(
            message=agent_message,
            conversation_id=conversation_id,
            has_results=False
        )
    
    def _handle_search(self, agent_message: str, conversation_id: str, conv: dict) -> AgentResponse:
        """Parse search and query database."""
        try:
            # Parse [SEARCH: car_make=Toyota, ...]
            search_part = agent_message.split("[SEARCH:")[1].split("]")[0]
            params = {}
            for param in search_part.split(","):
                if "=" in param:
                    key, val = param.split("=", 1)
                    params[key.strip()] = val.strip()
            
            # Build query
            car_make = params.get("car_make", "").strip()
            platforms_str = params.get("platforms", "all").strip()
            
            if platforms_str.lower() == "all":
                platforms = ["opensooq", "dubizzle", "sooqcars"]
            else:
                platforms = [p.strip() for p in platforms_str.split("|")]
            
            query_dict = {"car_make": [car_make], "platforms": platforms}
            
            # Store extracted params for context
            conv["extracted"]["car_make"] = car_make
            
            if "model" in params:
                query_dict["model"] = [params["model"]]
                conv["extracted"]["model"] = params["model"]
            if "year" in params:
                year_param = params["year"]
                # Handle year ranges like "2018-2021" or single years
                if "-" in str(year_param):
                    # Parse year range
                    try:
                        start_year, end_year = year_param.split("-")
                        query_dict["year"] = list(range(int(start_year.strip()), int(end_year.strip()) + 1))
                    except:
                        # If parsing fails, skip year filter
                        pass
                else:
                    try:
                        query_dict["year"] = [int(year_param)]
                    except:
                        # If parsing fails, skip year filter
                        pass
                conv["extracted"]["year"] = year_param
            if "condition" in params:
                query_dict["condition"] = [params["condition"]]
                conv["extracted"]["condition"] = params["condition"]
            if "body_type" in params:
                query_dict["body_type"] = [params["body_type"]]
                conv["extracted"]["body_type"] = params["body_type"]
            
            # Search database
            from apps.api.car_repository import CarQuery
            logger.info(f"Executing search with query: {query_dict}")
            car_query = CarQuery(**query_dict)
            cars = self.repo.find_all(car_query)
            logger.info(f"Found {len(cars)} cars")
            
            # Generate follow-up
            followup_prompt = f"""You searched and found {len(cars)} {car_make} cars.

Respond with:
1. The count: "We have {len(cars)} {car_make} listings!"
2. If many (>50), ask 1 question to narrow down
3. If few (<50), show them

Your response:"""
            
            followup = self.llm.generate(followup_prompt, temperature=0.7, max_tokens=200)
            
            # Format results
            car_summaries = []
            for car in cars[:10]:
                car_summaries.append({
                    "id": str(car.id),
                    "car_make": car.car_make,
                    "model": car.model,
                    "year": car.year,
                    "price": {"amount": car.price.amount, "currency": car.price.currency},
                    "platform": car.platform,
                    "url": car.url,
                    "city": car.city
                })
            
            conv["messages"].append({"role": "agent", "content": followup})
            
            return AgentResponse(
                message=followup,
                conversation_id=conversation_id,
                has_results=len(cars) <= 50,
                cars=car_summaries if len(cars) <= 50 else None,
                total_count=len(cars)
            )
            
        except Exception as e:
            logger.error(f"Search failed: {e}", exc_info=True)
            return AgentResponse(
                message="Oops! Had a hiccup. Can you tell me the brand again?",
                conversation_id=conversation_id,
                has_results=False
            )
    
    def _format_context(self, conv: dict) -> str:
        """Format conversation history with extracted params."""
        if not conv["messages"]:
            return "New conversation"
        
        history = []
        
        # Add extracted parameters if any
        if conv.get("extracted"):
            params = ", ".join([f"{k}={v}" for k, v in conv["extracted"].items()])
            history.append(f"Extracted so far: {params}")
        
        # Add recent messages
        for msg in conv["messages"][-4:]:
            role = msg["role"].capitalize()
            content = msg['content'][:200]  # Limit length
            history.append(f"{role}: {content}")
        
        return "\n".join(history)
