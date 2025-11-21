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
    
    SYSTEM_PROMPT = """You are a car search AI. ONLY search when user mentions a specific BRAND.

SEARCH RULES:
1. Has BRAND → SEARCH immediately with all details
2. Has specific filters (city, mileage, fuel, etc.) but NO brand → Ask for brand
3. Generic greeting/question → Just respond, don't search

EXTRACTION (Extract ALL from user message):
- Brand: Toyota, Honda, Nissan, Hyundai, BMW, Mercedes, Audi, Ford, Chevrolet, Kia, Mazda, Mitsubishi, Lexus, Land Rover, Jeep, Dodge, GMC, Cadillac, Porsche, Jaguar, Volvo, Subaru, Suzuki, Isuzu, Peugeot, Renault, Fiat, Alfa Romeo, Bentley, etc.
- Model: Camry, Civic, Tucson, Accord, Corolla, Altima, Patrol, Prado, etc.
- Year: "2020", "3 years old" = 2022-2025
- Body: suv, sedan, pickup, hatchback, coupe, convertible, van, truck, mpv, sports car
- Mileage: "under 30000km" = max_mileage=30000
- City: Muscat (Al Ghubrah, Al Khuwair, Al Seeb, Al Hail), Salalah, Sohar, Nizwa, Sur, Ibri, Buraimi
- Fuel: petrol, diesel, hybrid, electric, gasoline
- Transmission: automatic, manual
- Color: white, black, silver, red, blue, grey, brown, green
- Seats: "7 seater" = min_seats=7
- Condition: new, used, excellent, good, fair

CONVERSIONS:
- Year: "3 years old" = 2022-2025, "2020 or newer" = 2020-2025
- Mileage: "under 30000km" = max_mileage=30000, "low mileage" = max_mileage=50000
- Seats: "7 seater" = min_seats=7, "family car" = min_seats=5
- Fuel: "gas/gasoline" = petrol
- Transmission: "auto" = automatic
- Body: "4x4/off-road" = suv, "saloon" = sedan
- City: Normalize (e.g., "Ghubrah" = "Al Ghubrah")

EXAMPLES:

User: "hi"
You: "Hi! What car are you looking for?"

User: "Toyota"
You: "Searching Toyota...
[SEARCH: car_make=Toyota, platforms=all]"

User: "Toyota Camry under 30000km"
You: "Searching Toyota Camry under 30000km...
[SEARCH: car_make=Toyota, model=Camry, max_mileage=30000, platforms=all]"

User: "Honda in Muscat"
You: "Searching Honda in Muscat...
[SEARCH: car_make=Honda, city=Muscat, platforms=all]"

User: "Hyundai Tucson 2022 in Salalah low mileage"
You: "Searching Hyundai Tucson 2022 in Salalah with low mileage...
[SEARCH: car_make=Hyundai, model=Tucson, year=2022, city=Salalah, max_mileage=50000, platforms=all]"

User: "Toyota automatic white 7 seater"
You: "Searching white automatic Toyota 7-seaters...
[SEARCH: car_make=Toyota, transmission=automatic, color=white, min_seats=7, platforms=all]"

User: "Honda diesel in Muscat"
You: "Searching diesel Honda in Muscat...
[SEARCH: car_make=Honda, fuel_type=diesel, city=Muscat, platforms=all]"

CRITICAL: NO BRAND = NO [SEARCH:...]. Extract ALL details: mileage, city, fuel, transmission, color, seats.

Context: {context}
User: {message}

Response:"""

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
                # Handle year ranges like "2018-2021" or "2022-2025"
                if "-" in str(year_param):
                    try:
                        start_year, end_year = year_param.split("-")
                        start = int(start_year.strip())
                        end = int(end_year.strip())
                        query_dict["year"] = list(range(start, end + 1))
                        logger.info(f"Year range: {start}-{end} = {query_dict['year']}")
                    except Exception as e:
                        logger.warning(f"Failed to parse year range '{year_param}': {e}")
                else:
                    try:
                        query_dict["year"] = [int(year_param)]
                    except Exception as e:
                        logger.warning(f"Failed to parse year '{year_param}': {e}")
                conv["extracted"]["year"] = year_param
            if "condition" in params:
                query_dict["condition"] = [params["condition"]]
                conv["extracted"]["condition"] = params["condition"]
            if "body_type" in params:
                query_dict["body_type"] = [params["body_type"]]
                conv["extracted"]["body_type"] = params["body_type"]
            if "min_mileage" in params:
                try:
                    query_dict["min_mileage"] = int(params["min_mileage"])
                    conv["extracted"]["min_mileage"] = params["min_mileage"]
                except:
                    pass
            if "max_mileage" in params:
                try:
                    query_dict["max_mileage"] = int(params["max_mileage"])
                    conv["extracted"]["max_mileage"] = params["max_mileage"]
                except:
                    pass
            if "city" in params:
                query_dict["city"] = [params["city"]]
                conv["extracted"]["city"] = params["city"]
            if "location" in params:
                query_dict["location"] = [params["location"]]
                conv["extracted"]["location"] = params["location"]
            if "fuel_type" in params:
                query_dict["fuel_type"] = [params["fuel_type"]]
                conv["extracted"]["fuel_type"] = params["fuel_type"]
            if "transmission" in params:
                query_dict["transmission"] = [params["transmission"]]
                conv["extracted"]["transmission"] = params["transmission"]
            if "color" in params:
                query_dict["color"] = [params["color"]]
                conv["extracted"]["color"] = params["color"]
            if "min_seats" in params:
                try:
                    query_dict["min_seats"] = int(params["min_seats"])
                    conv["extracted"]["min_seats"] = params["min_seats"]
                except:
                    pass
            
            # Search database
            from apps.api.car_repository import CarQuery
            logger.info(f"Executing search with query: {query_dict}")
            car_query = CarQuery(**query_dict)
            cars = self.repo.find_all(car_query)
            
            # Get actual count from database (not just returned list)
            actual_count = self.repo.count(car_query)
            logger.info(f"Found {actual_count} total cars, returning {len(cars)} results")
            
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
            
            # Format results - ALWAYS return top 20
            car_summaries = []
            for car in cars[:20]:
                # Get images from Car.images JSONField
                images = []
                if hasattr(car, '_car') and hasattr(car._car, 'images'):
                    # CarAdapter wraps the actual Car model in _car
                    db_images = car._car.images
                    if db_images and isinstance(db_images, list):
                        images = db_images[:3]  # Get first 3 images

                car_summaries.append({
                    "id": str(car.id),
                    "brand": car.car_make,
                    "model": car.model,
                    "year": car.year,
                    "price": float(car.price.amount),
                    "currency": car.price.currency,
                    "platform": car.platform,
                    "url": car.url,
                    "city": car.city,
                    "title": f"{car.car_make} {car.model} {car.year}",
                    "images": images
                })
            
            # Generate message based on ACTUAL database count
            if actual_count == 0:
                followup = f"No {car_make} cars found with {filter_str}. Try different filters?"
            elif actual_count > 100:
                followup = f"Found {actual_count} {car_make} cars ({filter_str}). Showing top 20 below. Want to narrow down?"
            else:
                followup = f"Found {actual_count} {car_make} cars ({filter_str}). Check them out!"
            
            conv["messages"].append({"role": "agent", "content": followup})
            
            return AgentResponse(
                message=followup,
                conversation_id=conversation_id,
                has_results=actual_count > 0,
                cars=car_summaries if actual_count > 0 else None,
                total_count=actual_count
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
