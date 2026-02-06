"""
Multi-Agent Chat API endpoint with structured outputs.

This view orchestrates the Conversation Agent and Query Agent to provide
intelligent car search assistance with guaranteed buyer/seller gating.

Uses ADK InMemorySessionService for proper state management.
"""
import logging
import uuid
from datetime import timedelta
from statistics import mean
from typing import Dict, Any
from asgiref.sync import sync_to_async, async_to_sync
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.db.models import Q, When, Case, Value, BooleanField, Avg
from django.utils.timezone import now

from apps.api.conversation_agent_adk import process_message_adk
from apps.api.query_agent import execute_car_query
from apps.api.agent_models_v2 import CarSearchParams
from apps.api.serializers import (
    ChatMessageRequestSerializer,
    ChatMessageResponseSerializer
)
from apps.cars.models import Car
from apps.wizard.search_serlizers import (
    CarLandingResponseSerializer,
    SearchAnalysisRequestSerializer
)

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class MultiAgentChatViewSet(viewsets.ViewSet):
    """
    Multi-agent conversational AI for car search.

    Architecture:
    - Conversation Agent: Smart orchestrator with structured outputs
    - Query Agent: Database specialist with FunctionTool

    Flow:
    1. User sends message
    2. Conversation Agent analyzes and makes structured decision
    3. If ready_to_query=True, Query Agent executes search
    4. Return results or next question to user
    """

    @action(detail=False, methods=['post'], url_path='message', permission_classes=[AllowAny])
    def send_message(self, request):
        """
        Process user message with multi-agent system using ADK sessions.

        Request body:
            {
                "message": "I want a Toyota Camry",
                "conversation_id": "optional-uuid"
            }

        Response:
            {
                "message": "Response to user",
                "conversation_id": "uuid",
                "has_results": true/false,
                "cars": [...] or null,
                "total_count": 0,
                "ready_to_query": false,
                "user_role": "buyer" | "seller" | null
            }
        """
        # Validate request
        serializer = ChatMessageRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {'error': 'Invalid request', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        message = serializer.validated_data['message']
        conversation_id = serializer.validated_data.get('conversation_id') or str(uuid.uuid4())

        # Ensure conversation_id is a string (DRF validator returns UUID object)
        conversation_id = str(conversation_id)

        logger.info(f"Processing message for conversation {conversation_id}: {message[:100]}")

        try:
            # Process message with ADK (wrap async call for WSGI compatibility)
            agent_result = async_to_sync(process_message_adk)(
                user_message=message,
                conversation_id=conversation_id,
                user_id=str(request.user.id) if request.user.is_authenticated else "anonymous"
            )

            logger.info(f"Agent result: ready_to_query={agent_result.get('ready_to_query')}, "
                       f"has_user_role={agent_result.get('has_user_role')}, "
                       f"user_role={agent_result.get('user_role')}")

            # Prepare response
            response_data = {
                "message": agent_result["message"],
                "conversation_id": conversation_id,
                "has_results": False,
                "cars": None,
                "total_count": 0,
                "ready_to_query": agent_result["ready_to_query"],
                "user_role": agent_result.get("user_role"),
                "analysis_data": None,
                "follow_up_question": agent_result.get("follow_up_question"),
                "debug": agent_result.get("debug", {})
            }

            # VALIDATION: Don't trust LLM blindly - verify all required fields exist
            if agent_result["ready_to_query"]:
                session_state = agent_result.get("session_state", {})
                extracted = session_state.get("extracted_fields", {})
                inferred = session_state.get("inferred_fields", {})
                merged_fields = {**extracted, **inferred}


                # Check minimum required fields (only brand and user_role are truly required)
                required_fields = ["brand"]  # Model, body_type, year are optional
                has_all_fields = all(
                    field in merged_fields and merged_fields[field]
                    for field in required_fields
                )
                has_user_role = agent_result.get("user_role") is not None

                # Override LLM decision if fields missing
                if not (has_all_fields and has_user_role):
                    missing = [f for f in required_fields if f not in merged_fields or not merged_fields[f]]
                    if not has_user_role:
                        missing.insert(0, "user_role")
                    logger.warning(
                        f"LLM set ready_to_query=True but missing fields: {missing}. "
                        f"Overriding to False."
                    )
                    agent_result["ready_to_query"] = False
                    response_data["ready_to_query"] = False

            # If ready to query, execute analysis search
            if agent_result["ready_to_query"]:
                logger.info("Ready to query database. Building search-analysis params...")

                try:
                    # Merge extracted and inferred fields from session state
                    session_state = agent_result.get("session_state", {})
                    merged_extracted = session_state.get("extracted_fields", {})
                    merged_inferred = session_state.get("inferred_fields", {})
                    merged_fields = {**merged_extracted, **merged_inferred}

                    # Ensure car_make is present
                    if "brand" not in merged_fields and "car_make" not in merged_fields:
                        raise ValueError("Cannot build search params without brand/car_make")

                    # Build request data for SearchAnalysisRequestSerializer
                    car_makes = merged_fields.get("brand") or merged_fields.get("car_make")
                    if isinstance(car_makes, str):
                        car_makes = [car_makes]

                    search_request = {
                        "role": agent_result.get("user_role", "buyer"),
                        "car_makes": car_makes,
                        "city": "Muscat",  # Hardcoded as per requirement
                    }

                    # Add optional fields
                    if "model" in merged_fields:
                        models = merged_fields["model"]
                        search_request["models"] = [models] if isinstance(models, str) else models

                    if "body_type" in merged_fields:
                        body_types = merged_fields["body_type"]
                        search_request["body_types"] = [body_types] if isinstance(body_types, str) else body_types

                    if "year" in merged_fields:
                        years = merged_fields["year"]
                        if isinstance(years, (str, int)):
                            years = [int(years)]
                        elif isinstance(years, list):
                            years = [int(y) for y in years if y]
                        search_request["year"] = years

                    if "min_mileage" in merged_fields:
                        search_request["kilometers_min"] = merged_fields["min_mileage"]
                    if "max_mileage" in merged_fields:
                        search_request["kilometers_max"] = merged_fields["max_mileage"]

                    logger.info(f"Executing search-analysis with params: {search_request}")
                    logger.warning(f"QUERY DEBUG - extracted: {merged_extracted}, inferred: {merged_inferred}")
                    logger.warning(f"QUERY DEBUG - final brand(s): {car_makes}")

                    # Execute the search-analysis logic (same as SearchAnalysisView)
                    queryset = Car.objects.filter(is_available=True, is_deleted=False)

                    # Apply filters
                    if search_request.get("city"):
                        queryset = queryset.filter(Q(location__icontains=search_request["city"]))

                    if search_request.get("car_makes"):
                        from apps.cars.models import Brand
                        import re
                        brand_ids = []
                        for make in search_request["car_makes"]:
                            # Normalize: remove hyphens/spaces for comparison
                            normalized_make = re.sub(r'[\s\-]', '', make.lower())
                            # Find brands where normalized name/slug matches
                            for brand in Brand.objects.all():
                                normalized_name = re.sub(r'[\s\-]', '', brand.name.lower())
                                normalized_slug = re.sub(r'[\s\-]', '', brand.slug.lower()) if brand.slug else ''
                                if (normalized_make in normalized_name or
                                    normalized_name in normalized_make or
                                    normalized_make in normalized_slug or
                                    make.lower() in brand.name.lower()):
                                    brand_ids.append(brand.id)
                        logger.info(f"BRAND MATCH DEBUG - looking for: {search_request['car_makes']}, found IDs: {brand_ids}")
                        if brand_ids:
                            queryset = queryset.filter(brand_id__in=brand_ids)
                        else:
                            logger.error(f"NO BRAND MATCH for: {search_request['car_makes']}")

                    if search_request.get("models"):
                        query = Q()
                        for model in search_request["models"]:
                            query |= Q(model__name__icontains=model)
                        queryset = queryset.filter(query)

                    if search_request.get("body_types"):
                        query = Q()
                        for body_type in search_request["body_types"]:
                            query |= Q(body_type__name__icontains=body_type)
                        queryset = queryset.filter(query)

                    if search_request.get("year"):
                        queryset = queryset.filter(year__in=search_request["year"])

                    if search_request.get("kilometers_min"):
                        queryset = queryset.filter(mileage__gte=search_request["kilometers_min"])

                    if search_request.get("kilometers_max"):
                        queryset = queryset.filter(mileage__lte=search_request["kilometers_max"])

                    queryset = queryset.order_by("price")

                    # Calculate past 3 months statistics
                    three_months_ago = now() - timedelta(days=90)
                    past_3_months_cars = queryset.filter(created_at__gte=three_months_ago)

                    prices = [car.price for car in past_3_months_cars if car.price is not None]
                    mileages = [car.mileage or 0 for car in past_3_months_cars]

                    if not prices:
                        prices = [0]
                    if not mileages:
                        mileages = [0]

                    best_deals = [car.id for car in past_3_months_cars.filter(price__lt=mean(prices))[:5]] if prices and prices[0] > 0 else []

                    past_3_months_stats = {
                        "total_listings": len(past_3_months_cars),
                        "average_price": round(mean(prices), 2),
                        "price_range": {
                            "min": min(prices),
                            "middle": round(mean(prices), 2),
                            "max": max(prices),
                        },
                        "mileage_range": {
                            "min": min(mileages),
                            "middle": round(mean(mileages), 2),
                            "max": max(mileages),
                        },
                    }

                    # Annotate cars with best_deal flag
                    queryset = queryset.annotate(
                        is_best_deal=Case(
                            When(id__in=best_deals, then=Value(True)),
                            default=Value(False)
                        )
                    )

                    # Find recommended cars (priced below average for exact same car)
                    recommended_cars = []
                    car_deals = []

                    for car in cars_limited:
                        # Calculate average price for this exact car spec across ALL records
                        avg_price_query = Car.objects.filter(
                            is_available=True,
                            is_deleted=False,
                            brand=car.brand,
                            model=car.model,
                            year=car.year,
                            body_type=car.body_type,
                            price__isnull=False,
                            price__gt=0
                        ).aggregate(avg_price=Avg('price'))

                        avg_price = avg_price_query['avg_price']

                        if avg_price and car.price and car.price < avg_price:
                            discount_percentage = ((avg_price - car.price) / avg_price) * 100
                            car_deals.append({
                                'car': car,
                                'avg_price': round(avg_price, 2),
                                'discount_percentage': round(discount_percentage, 2)
                            })

                    # Sort by best discount and take top 2 (from limited set)
                    car_deals.sort(key=lambda x: x['discount_percentage'], reverse=True)
                    top_2_deals = car_deals[:2]

                    for deal in top_2_deals:
                        car_data = CarLandingResponseSerializer(deal['car']).data
                        car_data['average_price'] = deal['avg_price']
                        car_data['discount_percentage'] = deal['discount_percentage']
                        recommended_cars.append(car_data)

                    # Limit response size to keep chat fast
                    max_cars = 20
                    total_count = queryset.count()
                    cars_limited = list(queryset.order_by("-is_best_deal")[:max_cars])

                    # Build analysis response
                    analysis_data = {
                        **search_request,
                        "car_make": search_request.get("car_makes"),
                        "model": search_request.get("models"),
                        "body_type": search_request.get("body_types"),
                        "past_3_months_stats": past_3_months_stats,
                        "total_active_ads": total_count,
                        "returned_count": len(cars_limited),
                        "recommended_cars": recommended_cars,
                        "cars": [
                            CarLandingResponseSerializer(car).data
                            for car in cars_limited
                        ]
                    }

                    # Update response
                    response_data["has_results"] = True
                    response_data["analysis_data"] = analysis_data
                    response_data["total_count"] = total_count

                    # Update message
                    if total_count > 0:
                        response_data["message"] = (
                            f"Great! I found {total_count} cars matching your criteria. "
                            f"Here are the top {len(cars_limited)} results."
                        )
                        # If we still need clarification, ask a follow-up question.
                        follow_up = agent_result.get("follow_up_question")
                        if follow_up:
                            response_data["message"] = f"{response_data['message']} {follow_up}"
                    else:
                        response_data["message"] = (
                            f"I couldn't find any cars matching your criteria. "
                            f"Try adjusting your filters or let me know what else you're looking for!"
                        )

                    logger.info(f"Analysis completed: count={queryset.count()}")

                except Exception as query_error:
                    logger.error(f"Analysis execution failed: {query_error}", exc_info=True)
                    response_data["message"] = (
                        "I encountered an issue searching for cars. "
                        "Could you try rephrasing your request?"
                    )
                    response_data["debug"]["query_error"] = str(query_error)

            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Chat error: {e}", exc_info=True)
            return Response(
                {
                    'error': 'Failed to process message',
                    'details': str(e)
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['get'], url_path='health')
    def health(self, request):
        """Check agent health."""
        try:
            from apps.api.conversation_agent_adk import get_session_service, get_decision_agent

            # Verify services are available
            session_service = get_session_service()
            decision_agent = get_decision_agent()

            return Response({
                'status': 'healthy',
                'agents': {
                    'conversation': {
                        'model': decision_agent.get('model', 'openrouter'),
                        'available': True,
                        'using_adk_sessions': True
                    },
                    'query': {
                        'available': True
                    }
                },
                'session_service': 'RedisSessionService'
            })
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return Response({
                'status': 'unhealthy',
                'error': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    @action(detail=False, methods=['delete'], url_path='conversation/(?P<conversation_id>[^/.]+)')
    def delete_conversation(self, request, conversation_id=None):
        """
        Delete conversation history (session).

        Note: For InMemorySessionService, sessions are automatically cleared on restart.
        For production, use VertexAISessionService with persistent storage.
        """
        # Note: InMemorySessionService doesn't expose a delete method
        # Sessions will be cleared on restart
        return Response({
            'message': 'Conversation sessions are managed by ADK SessionService. '
                      'They will be cleared on service restart.'
        })
