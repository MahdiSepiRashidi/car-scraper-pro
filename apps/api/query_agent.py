"""
Query Agent - Database specialist for car search.

This agent is responsible for:
1. Receiving structured CarSearchParams
2. Executing database queries via Django ORM
3. Returning structured QueryResponse

Uses ADK's FunctionTool to wrap the database query function.
"""
import logging
from typing import Dict, Any, List, Optional
from google.adk.agents import Agent
from google.adk.tools import FunctionTool

from apps.api.car_repository import DjangoCarRepository, CarQuery
from apps.api.agent_models_v2 import CarSearchParams, QueryResponse, CarSummary

logger = logging.getLogger(__name__)


def execute_car_query(
    car_make: List[str],
    model: Optional[List[str]] = None,
    year: Optional[List[int]] = None,
    body_type: Optional[List[str]] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_mileage: Optional[int] = None,
    max_mileage: Optional[int] = None,
    city: Optional[List[str]] = None,
    location: Optional[List[str]] = None,
    fuel_type: Optional[List[str]] = None,
    transmission: Optional[List[str]] = None,
    color: Optional[List[str]] = None,
    min_seats: Optional[int] = None,
    max_seats: Optional[int] = None,
    condition: Optional[List[str]] = None,
    platforms: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Execute structured car search query against the database.

    This function is wrapped as a FunctionTool for the Query Agent.
    ADK will auto-generate the schema from these type hints.

    Args:
        car_make: Brand names (required, e.g., ["Toyota", "Honda"])
        model: Model names (optional, e.g., ["Camry", "Civic"])
        year: Manufacturing years (optional, e.g., [2020, 2021, 2022])
        body_type: Body types (optional, e.g., ["suv", "sedan"])
        min_price: Minimum price in OMR (optional)
        max_price: Maximum price in OMR (optional)
        min_mileage: Minimum mileage in km (optional)
        max_mileage: Maximum mileage in km (optional)
        city: Cities in Oman (optional, e.g., ["Muscat", "Salalah"])
        location: Specific locations (optional)
        fuel_type: Fuel types (optional, e.g., ["petrol", "diesel"])
        transmission: Transmission types (optional, e.g., ["automatic"])
        color: Colors (optional, e.g., ["white", "black"])
        min_seats: Minimum seats (optional)
        max_seats: Maximum seats (optional)
        condition: Condition (optional, e.g., ["new", "used"])
        platforms: Platforms to search (optional, defaults to all)

    Returns:
        dict: {
            "status": "success" | "error" | "no_results",
            "total_count": int,
            "results": List[dict],
            "filters_applied": dict,
            "message": str,
            "error": Optional[str]
        }
    """
    try:
        # Initialize repository
        repo = DjangoCarRepository()

        # Build CarQuery object
        query_dict = {
            "car_make": car_make,
            "platforms": platforms or ["opensooq", "dubizzle", "sooqcars"]
        }

        # Add optional filters
        if model:
            query_dict["model"] = model
        if year:
            query_dict["year"] = year
        if body_type:
            query_dict["body_type"] = body_type
        if min_price is not None:
            query_dict["min_price"] = min_price
        if max_price is not None:
            query_dict["max_price"] = max_price
        if min_mileage is not None:
            query_dict["min_mileage"] = min_mileage
        if max_mileage is not None:
            query_dict["max_mileage"] = max_mileage
        if city:
            query_dict["city"] = city
        if location:
            query_dict["location"] = location
        if fuel_type:
            query_dict["fuel_type"] = fuel_type
        if transmission:
            query_dict["transmission"] = transmission
        if color:
            query_dict["color"] = color
        if min_seats is not None:
            query_dict["min_seats"] = min_seats
        if max_seats is not None:
            query_dict["max_seats"] = max_seats
        if condition:
            query_dict["condition"] = condition

        logger.info(f"Executing query with params: {query_dict}")

        # Create CarQuery and execute
        car_query = CarQuery(**query_dict)
        cars = repo.find_all(car_query)
        total_count = repo.count(car_query)

        logger.info(f"Found {total_count} total cars, returning {len(cars)} results")

        # Format results
        car_summaries = []
        for car in cars[:20]:  # Limit to top 20
            summary = {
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
            }

            # Add optional fields if available
            if hasattr(car, '_car'):
                django_car = car._car
                if hasattr(django_car, 'mileage') and django_car.mileage:
                    summary["mileage"] = django_car.mileage
                if hasattr(django_car, 'transmission') and django_car.transmission:
                    summary["transmission"] = django_car.transmission
                if hasattr(django_car, 'fuel_type') and django_car.fuel_type:
                    summary["fuel_type"] = django_car.fuel_type
                if hasattr(django_car, 'condition') and django_car.condition:
                    summary["condition"] = django_car.condition
                if hasattr(django_car, 'main_image_url') and django_car.main_image_url:
                    summary["main_image_url"] = django_car.main_image_url

            car_summaries.append(summary)

        # Build filters_applied for context
        filters_applied = {}
        if model:
            filters_applied["model"] = model
        if year:
            filters_applied["year"] = year
        if city:
            filters_applied["city"] = city
        if body_type:
            filters_applied["body_type"] = body_type
        if max_mileage:
            filters_applied["max_mileage"] = max_mileage

        # Generate message
        if total_count == 0:
            status = "no_results"
            message = f"No {car_make[0]} cars found"
            if filters_applied:
                filter_str = ", ".join([f"{k}={v}" for k, v in filters_applied.items()])
                message += f" with filters: {filter_str}"
            message += ". Try adjusting your search criteria."
        elif total_count > 100:
            status = "success"
            message = f"Found {total_count} {car_make[0]} cars"
            if filters_applied:
                filter_str = ", ".join([f"{k}: {v}" for k, v in filters_applied.items()])
                message += f" ({filter_str})"
            message += f". Showing top 20. Consider narrowing down your search."
        else:
            status = "success"
            message = f"Found {total_count} {car_make[0]} cars"
            if filters_applied:
                filter_str = ", ".join([f"{k}: {v}" for k, v in filters_applied.items()])
                message += f" ({filter_str})"
            message += "."

        return {
            "status": status,
            "total_count": total_count,
            "results": car_summaries,
            "filters_applied": filters_applied,
            "message": message,
            "error": None
        }

    except Exception as e:
        logger.error(f"Query execution failed: {e}", exc_info=True)
        return {
            "status": "error",
            "total_count": 0,
            "results": [],
            "filters_applied": {},
            "message": "Database query failed. Please try again.",
            "error": str(e)
        }


# Create the Query Agent with FunctionTool
query_agent = Agent(
    name="QueryAgent",
    model="gemini-2.0-flash-lite",  # Simple task, use lite model
    instruction="""You are a database query specialist for car searches.

Your job is to:
1. Receive structured search parameters from the Conversation Agent
2. Execute the database query using the execute_car_query tool
3. Return the results in a structured format

Always use the execute_car_query tool when asked to search for cars.
Be precise with the parameters and ensure all required fields are provided.""",
    tools=[FunctionTool(execute_car_query)]
)


logger.info("Query Agent initialized successfully")
