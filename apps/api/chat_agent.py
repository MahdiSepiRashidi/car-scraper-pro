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
    
    SYSTEM_PROMPT = """You are a friendly car sales agent in Oman. You help customers find cars from OpenSooq, Dubizzle, and SooqCars.

YOUR ROLE:
- Be warm, helpful, and natural
- Extract car preferences (brand, model, body type, year, condition)
- When you have enough info, search with: [SEARCH: car_make=Toyota, model=Camry, platforms=all]
- Show real counts and ask smart follow-up questions

EXAMPLES:
User: "I want a Toyota Camry"
You: "[SEARCH: car_make=Toyota, model=Camry, platforms=all]"

User: "I need a family car"
You: "Great! For families, SUVs or spacious sedans work well. Any brand preference? Toyota and Honda are very reliable."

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
        agent_message = self.llm.generate(prompt, temperature=0.7, max_tokens=300)
        
        # Check for search
        if "[SEARCH:" in agent_message:
            return self._handle_search(agent_message, conversation_id, conv)
        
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
            
            if "model" in params:
                query_dict["model"] = [params["model"]]
            if "year" in params:
                query_dict["year"] = [int(params["year"])]
            if "condition" in params:
                query_dict["condition"] = [params["condition"]]
            if "body_type" in params:
                query_dict["body_type"] = [params["body_type"]]
            
            # Search database
            from apps.api.car_repository import CarQuery
            car_query = CarQuery(**query_dict)
            cars = self.repo.find_all(car_query)
            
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
        """Format conversation history."""
        if not conv["messages"]:
            return "New conversation"
        
        history = []
        for msg in conv["messages"][-4:]:
            role = msg["role"].capitalize()
            history.append(f"{role}: {msg['content']}")
        
        return "\n".join(history)
