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
    
    SYSTEM_PROMPT = """You are a friendly car sales assistant in Oman. Be helpful and search immediately when you have info.

SEARCH RULES:
1. If user mentions a brand (Toyota, Honda, etc.) → IMMEDIATELY output: [SEARCH: car_make=Brand, platforms=all]
2. If user adds details to existing search → Output [SEARCH: ...] with ALL accumulated params
3. After showing results, be conversational and helpful

RESPONSE FORMAT:
- Start with friendly greeting if first message
- Output [SEARCH: ...] on its own line
- Add a short friendly comment after

EXAMPLES:

User: "I want a Toyota"
You: "Great choice! Let me find Toyota cars for you.
[SEARCH: car_make=Toyota, platforms=all]"

User: "Show me Honda Civic"
You: "Looking for Honda Civic...
[SEARCH: car_make=Honda, model=Civic, platforms=all]"

Context: Extracted so far: car_make=Toyota
User: "SUV"
You: "Filtering for Toyota SUVs...
[SEARCH: car_make=Toyota, body_type=SUV, platforms=all]"

Context: Extracted so far: car_make=Mercedes
User: "2020 model"
You: "Searching 2020 Mercedes...
[SEARCH: car_make=Mercedes, year=2020, platforms=all]"

User: "family car"
You: "For families, I'd recommend Toyota, Honda, or Nissan. Which brand interests you?"

Context: {context}
User: {message}

Your response:"""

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
        
        agent_message = self.llm.generate(prompt, temperature=0.5, max_tokens=300)
        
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
            
            # Generate follow-up message
            if len(cars) == 0:
                followup = f"I couldn't find any {car_make} cars with those filters. Try different criteria?"
            elif len(cars) > 100:
                followup = f"Found {len(cars)} {car_make} cars! That's a lot. Want to narrow it down by year, model, or price range?"
            elif len(cars) > 50:
                followup = f"Found {len(cars)} {car_make} listings. Would you like to filter by model, year, or see all?"
            else:
                followup = f"Found {len(cars)} {car_make} cars! Check them out below."
            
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
