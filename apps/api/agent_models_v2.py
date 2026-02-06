"""
Pydantic models for multi-agent car search system with structured outputs.

These models define the schemas for:
1. Conversation Agent decisions (structured outputs from LLM)
2. Car search parameters (extracted from user messages)
3. Query responses (results from database)
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Literal, Dict, Any
from decimal import Decimal


# ============================================================================
# Conversation Agent Models (Structured Outputs)
# ============================================================================

class ConversationDecision(BaseModel):
    """
    Agent's structured decision on next action.

    This is the output schema for the Conversation Agent, ensuring
    predictable and parsable decisions every turn.
    """
    has_user_role: bool = Field(
        description="Whether we know if user is buyer or seller"
    )
    user_role: Optional[Literal["buyer", "seller"]] = Field(
        None,
        description="User's role if known (buyer or seller)"
    )
    ready_to_query: bool = Field(
        description="Whether we have minimum required info to query database (user_role + brand)."
    )
    missing_critical_fields: List[str] = Field(
        default_factory=list,
        description="Critical fields still needed before querying (e.g., ['user_role'], ['brand'])"
    )
    inferred_fields: Dict[str, Any] = Field(
        default_factory=dict,
        description="Fields auto-detected from context (e.g., {'brand': 'Toyota', 'model': 'Camry', 'body_type': 'sedan'})"
    )
    extracted_fields: Dict[str, Any] = Field(
        default_factory=dict,
        description="Fields explicitly mentioned by user (e.g., {'city': 'Muscat', 'max_price': 15000})"
    )
    next_question: Optional[str] = Field(
        None,
        description="Question to ask user if not ready to query"
    )
    follow_up_question: Optional[str] = Field(
        None,
        description="Optional question to refine results when ready to query"
    )
    user_facing_message: str = Field(
        description="Natural language response to show the user"
    )
    reasoning: str = Field(
        description="Internal reasoning for this decision (for debugging)"
    )


class CarSearchParams(BaseModel):
    """
    Extracted and validated search parameters for database query.

    This model represents all possible filter fields that can be applied
    to car search queries. Maps directly to CarQuery in car_repository.py.
    """
    # Required field
    car_make: List[str] = Field(
        ...,
        description="Brand names (required, e.g., ['Toyota', 'Honda'])",
        min_length=1
    )

    # Optional filters
    model: Optional[List[str]] = Field(
        None,
        description="Model names (e.g., ['Camry', 'Accord'])"
    )
    year: Optional[List[int]] = Field(
        None,
        description="Manufacturing years (e.g., [2020, 2021, 2022])"
    )
    body_type: Optional[List[str]] = Field(
        None,
        description="Body types: suv, sedan, pickup, hatchback, coupe, convertible, van, truck, mpv"
    )

    # Price filters
    min_price: Optional[float] = Field(
        None,
        description="Minimum price in OMR",
        ge=0
    )
    max_price: Optional[float] = Field(
        None,
        description="Maximum price in OMR",
        ge=0
    )

    # Mileage filters
    min_mileage: Optional[int] = Field(
        None,
        description="Minimum mileage in km",
        ge=0
    )
    max_mileage: Optional[int] = Field(
        None,
        description="Maximum mileage in km",
        ge=0
    )

    # Location
    city: Optional[List[str]] = Field(
        None,
        description="Cities in Oman: Muscat, Salalah, Sohar, Nizwa, Sur, Ibri, Buraimi"
    )
    location: Optional[List[str]] = Field(
        None,
        description="Specific locations within cities"
    )

    # Technical specs
    fuel_type: Optional[List[str]] = Field(
        None,
        description="Fuel types: petrol, diesel, hybrid, electric, gasoline"
    )
    transmission: Optional[List[str]] = Field(
        None,
        description="Transmission: automatic, manual, cvt, semi_automatic"
    )

    # Appearance
    color: Optional[List[str]] = Field(
        None,
        description="Colors (e.g., ['white', 'black', 'silver'])"
    )

    # Capacity
    min_seats: Optional[int] = Field(
        None,
        description="Minimum number of seats",
        ge=1,
        le=12
    )
    max_seats: Optional[int] = Field(
        None,
        description="Maximum number of seats",
        ge=1,
        le=12
    )

    # Condition
    condition: Optional[List[str]] = Field(
        None,
        description="Condition: new, used, excellent, good, fair"
    )

    # Platforms (internal use)
    platforms: List[str] = Field(
        default=["opensooq", "dubizzle", "sooqcars"],
        description="Platforms to search (default: all)"
    )


# ============================================================================
# Query Agent Models (Database Results)
# ============================================================================

class CarSummary(BaseModel):
    """Summary of a single car listing for display."""
    id: str = Field(description="Car listing ID")
    brand: str = Field(description="Brand name")
    model: str = Field(description="Model name")
    year: int = Field(description="Manufacturing year")
    price: float = Field(description="Price in OMR")
    currency: str = Field(description="Currency code (OMR, AED, etc.)")
    platform: str = Field(description="Platform name (opensooq, dubizzle, sooqcars)")
    url: str = Field(description="Listing URL")
    city: Optional[str] = Field(None, description="City location")
    title: str = Field(description="Listing title")
    mileage: Optional[int] = Field(None, description="Mileage in km")
    transmission: Optional[str] = Field(None, description="Transmission type")
    fuel_type: Optional[str] = Field(None, description="Fuel type")
    condition: Optional[str] = Field(None, description="Condition")
    main_image_url: Optional[str] = Field(None, description="Main image URL")


class QueryResponse(BaseModel):
    """Response from Query Agent after database search."""
    status: Literal["success", "error", "no_results"] = Field(
        description="Query execution status"
    )
    total_count: int = Field(
        description="Total number of cars matching query",
        ge=0
    )
    results: List[CarSummary] = Field(
        default_factory=list,
        description="List of car summaries (max 20)"
    )
    filters_applied: Dict[str, Any] = Field(
        default_factory=dict,
        description="Filters that were applied to the query"
    )
    message: str = Field(
        description="Human-readable message about the results"
    )
    error: Optional[str] = Field(
        None,
        description="Error message if status is 'error'"
    )


# ============================================================================
# Smart Inference Maps (imported from unified model_intelligence module)
# ============================================================================

# Import from unified model intelligence module for 630+ mappings
try:
    from apps.common.model_intelligence import (
        MODEL_TO_BRAND_MAP,
        MODEL_BODY_MAP,
        infer_brand_from_model,
        infer_body_type_from_model,
        normalize_model_name,
        match_model,
        match_model_with_brand,
    )
except ImportError:
    # Fallback for backwards compatibility
    MODEL_TO_BRAND_MAP: Dict[str, tuple[str, str]] = {
        "camry": ("Toyota", "sedan"),
        "corolla": ("Toyota", "sedan"),
        "rav4": ("Toyota", "suv"),
        "civic": ("Honda", "sedan"),
        "accord": ("Honda", "sedan"),
        "cr-v": ("Honda", "suv"),
        "patrol": ("Nissan", "suv"),
        "altima": ("Nissan", "sedan"),
        "x5": ("BMW", "suv"),
        "tucson": ("Hyundai", "suv"),
        "sportage": ("Kia", "suv"),
        "wrangler": ("Jeep", "suv"),
        "range rover": ("Land Rover", "suv"),
    }
    MODEL_BODY_MAP = {}

    def infer_brand_from_model(model_name: str) -> Optional[tuple[str, str]]:
        model_lower = model_name.lower().strip()
        return MODEL_TO_BRAND_MAP.get(model_lower)

    def infer_body_type_from_model(model_name: str, brand_name: str = None) -> Optional[str]:
        result = MODEL_TO_BRAND_MAP.get(model_name.lower().strip())
        return result[1] if result else None

    def normalize_model_name(text: str) -> str:
        return text.lower().strip()

    def match_model(user_input: str) -> Optional[tuple[str, str]]:
        return None

    def match_model_with_brand(user_input: str) -> Optional[tuple[str, str, str]]:
        return None


def normalize_city_name(city: str) -> str:
    """
    Normalize city names for consistent querying.

    Examples:
        >>> normalize_city_name("ghubrah")
        "Muscat"
        >>> normalize_city_name("Seeb")
        "Muscat"
    """
    city_lower = city.lower().strip()

    # Muscat neighborhoods
    muscat_areas = ["ghubrah", "al ghubrah", "khuwair", "al khuwair",
                   "seeb", "al seeb", "hail", "al hail", "qurum",
                   "ruwi", "muttrah", "madinat qaboos"]

    if city_lower in muscat_areas or "muscat" in city_lower:
        return "Muscat"

    # Other major cities
    city_map = {
        "salalah": "Salalah",
        "sohar": "Sohar",
        "nizwa": "Nizwa",
        "sur": "Sur",
        "ibri": "Ibri",
        "buraimi": "Buraimi",
    }

    return city_map.get(city_lower, city.title())
