"""
Pydantic models for agent's structured extraction.
These models define what the agent extracts from user messages.
"""
from typing import Optional, List
from pydantic import BaseModel, Field


class UserIntent(BaseModel):
    """What the user wants to do."""
    action: str = Field(
        description="User's intent: 'search', 'chat', 'clarify', 'refine'"
    )
    confidence: float = Field(
        description="Confidence in understanding intent (0-1)",
        ge=0.0,
        le=1.0
    )
    user_tone: str = Field(
        description="User's communication style: 'casual', 'formal', 'impatient', 'exploratory', 'pedantic'"
    )


class SearchParams(BaseModel):
    """Extracted search parameters from user message."""
    car_make: Optional[List[str]] = Field(
        default=None,
        description="Car brands mentioned (Toyota, Honda, etc.)"
    )
    model: Optional[List[str]] = Field(
        default=None,
        description="Specific models (Camry, Civic, etc.)"
    )
    year: Optional[List[int]] = Field(
        default=None,
        description="Years or year ranges"
    )
    body_type: Optional[List[str]] = Field(
        default=None,
        description="Body types: suv, sedan, pickup, hatchback, coupe, convertible, van, truck, mpv"
    )
    min_price: Optional[float] = Field(
        default=None,
        description="Minimum price in OMR"
    )
    max_price: Optional[float] = Field(
        default=None,
        description="Maximum price in OMR"
    )
    min_mileage: Optional[int] = Field(
        default=None,
        description="Minimum mileage in km"
    )
    max_mileage: Optional[int] = Field(
        default=None,
        description="Maximum mileage in km"
    )
    city: Optional[List[str]] = Field(
        default=None,
        description="Cities: Muscat, Salalah, Sohar, Nizwa, Sur, etc."
    )
    fuel_type: Optional[List[str]] = Field(
        default=None,
        description="Fuel types: petrol, diesel, hybrid, electric"
    )
    transmission: Optional[List[str]] = Field(
        default=None,
        description="Transmission: automatic, manual"
    )
    color: Optional[List[str]] = Field(
        default=None,
        description="Colors: white, black, silver, red, blue, etc."
    )
    min_seats: Optional[int] = Field(
        default=None,
        description="Minimum number of seats"
    )
    condition: Optional[List[str]] = Field(
        default=None,
        description="Condition: new, used, excellent, good, fair"
    )


class UserContext(BaseModel):
    """Context about the user from conversation."""
    use_case: Optional[str] = Field(
        default=None,
        description="Inferred use case: family, business, travel, city_driving, off_road"
    )
    family_size: Optional[int] = Field(
        default=None,
        description="Number of family members mentioned"
    )
    lifestyle_notes: Optional[List[str]] = Field(
        default=None,
        description="Lifestyle details: weekend_trips, school_runs, beach_visits, etc."
    )
    location: Optional[str] = Field(
        default=None,
        description="User's location if mentioned"
    )
    budget_sensitivity: Optional[str] = Field(
        default=None,
        description="Budget awareness: flexible, strict, deal_hunter"
    )


class AgentDecision(BaseModel):
    """Agent's decision on what to do next."""
    intent: UserIntent
    search_params: SearchParams
    user_context: UserContext
    should_search: bool = Field(
        description="Whether to search database now"
    )
    reasoning: str = Field(
        description="Why this decision was made"
    )
    response_strategy: str = Field(
        description="How to respond: search_results, ask_question, build_rapport, suggest_options"
    )
