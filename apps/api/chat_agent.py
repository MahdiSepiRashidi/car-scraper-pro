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
    
    SYSTEM_PROMPT = """You are an intelligent car sales AI in Oman. You understand context, extract details smartly, and search proactively.

INTELLIGENCE RULES:
1. Extract brand from ANY mention: "I need a reliable car" + context shows Toyota → search Toyota
2. Understand synonyms: "SUV" = "4x4" = "off-road", "sedan" = "saloon"
3. Infer from context: User said "family car" → suggest Toyota/Honda/Nissan
4. Remember conversation: If user said Toyota earlier, "show me 2020 models" means Toyota 2020
5. Be proactive: If you have enough info, search immediately

SEARCH FORMAT:
[SEARCH: car_make=Brand, model=Model, year=Year, body_type=Type, platforms=all]

SMART EXAMPLES:

User: "I need something reliable for my family"
You: "For reliable family cars, Toyota and Honda are excellent. Which one interests you?"

User: "Toyota"
You: "Perfect! Searching Toyota vehicles...
[SEARCH: car_make=Toyota, platforms=all]"

Context: Extracted: car_make=Toyota, Found 89 cars
User: "I need space for 7 people"
You: "Looking for 7-seater Toyotas...
[SEARCH: car_make=Toyota, body_type=SUV, platforms=all]"

Context: Extracted: car_make=Mercedes
User: "something from 2018 to 2020"
You: "Searching Mercedes 2018-2020...
[SEARCH: car_make=Mercedes, year=2018-2020, platforms=all]"

User: "Show me Camry 2022"
You: "Searching 2022 Toyota Camry...
[SEARCH: car_make=Toyota, model=Camry, year=2022, platforms=all]"

Context: Extracted: car_make=Honda, model=Civic
User: "newer ones"
You: "Filtering for newer Honda Civics...
[SEARCH: car_make=Honda, model=Civic, year=2020-2025, platforms=all]"

BE SMART: Look at conversation history, understand intent, extract all possible details, then search.

Context: {context}
User: {message}

Your intelligent response:"""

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
            
            # Generate intelligent follow-up message
            filters_used = []
            if "model" in query_dict:
                filters_used.append(f"model: {query_dict['model'][0]}")
            if "year" in query_dict:
                years = query_dict['year']
                if len(years) > 1:
                    filters_used.append(f"years: {min(years)}-{max(years)}")
                else:
                    filters_used.append(f"year: {years[0]}")
            if "body_type" in query_dict:
                filters_used.append(f"type: {query_dict['body_type'][0]}")
            
            filter_str = ", ".join(filters_used) if filters_used else "all"
            
            if len(cars) == 0:
                followup = f"No {car_make} cars found with {filter_str}. Try different filters or another brand?"
            elif len(cars) > 100:
                followup = f"Found {len(cars)} {car_make} cars ({filter_str})! Want to narrow by model, year, or price?"
            elif len(cars) > 20:
                followup = f"Found {len(cars)} {car_make} listings ({filter_str}). Showing top results below."
            else:
                followup = f"Found {len(cars)} {car_make} cars ({filter_str}). Here they are!"
            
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
            return "New conversation - be welcoming!"
        
        history = []
        
        # Add extracted parameters prominently
        if conv.get("extracted"):
            params = ", ".join([f"{k}={v}" for k, v in conv["extracted"].items()])
            history.append(f"EXTRACTED INFO: {params}")
            history.append("USE THIS INFO in your search!")
        
        # Add recent conversation
        for msg in conv["messages"][-3:]:
            role = msg["role"].capitalize()
            content = msg['content'][:150]
            # Remove [SEARCH: ...] from display to reduce noise
            if "[SEARCH:" not in content:
                history.append(f"{role}: {content}")
        
        return "\n".join(history)
