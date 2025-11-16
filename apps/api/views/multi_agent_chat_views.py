"""
Multi-Agent Chat API endpoint with structured outputs.

This view orchestrates the Conversation Agent and Query Agent to provide
intelligent car search assistance with guaranteed buyer/seller gating.

Uses ADK InMemorySessionService for proper state management.
"""
import logging
import uuid
import asyncio
from typing import Dict, Any
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from apps.api.conversation_agent_adk import process_message_adk
from apps.api.query_agent import execute_car_query
from apps.api.agent_models_v2 import CarSearchParams
from apps.api.serializers import (
    ChatMessageRequestSerializer,
    ChatMessageResponseSerializer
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
            # Process message with ADK (async call in sync context)
            # Use nest_asyncio to handle nested event loops
            import nest_asyncio
            nest_asyncio.apply()

            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            agent_result = loop.run_until_complete(
                process_message_adk(
                    user_message=message,
                    conversation_id=conversation_id,
                    user_id=str(request.user.id) if request.user.is_authenticated else "anonymous"
                )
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
                "debug": agent_result.get("debug", {})
            }

            # If ready to query, execute database search
            if agent_result["ready_to_query"]:
                logger.info("Ready to query database. Building search params...")

                try:
                    # Get decision from agent result
                    decision = agent_result.get("decision")

                    # Merge extracted and inferred fields from session state
                    session_state = agent_result.get("session_state", {})
                    merged_extracted = session_state.get("extracted_fields", {})
                    merged_inferred = session_state.get("inferred_fields", {})

                    # Combine fields (inferred takes precedence for brand inference)
                    merged_fields = {**merged_extracted, **merged_inferred}

                    # Ensure car_make is present
                    if "brand" not in merged_fields and "car_make" not in merged_fields:
                        raise ValueError("Cannot build search params without brand/car_make")

                    # Build search params manually (same logic as build_search_params)
                    params = {}

                    # Handle brand/car_make
                    if "brand" in merged_fields:
                        params["car_make"] = [merged_fields["brand"]] if isinstance(merged_fields["brand"], str) else merged_fields["brand"]
                    elif "car_make" in merged_fields:
                        params["car_make"] = [merged_fields["car_make"]] if isinstance(merged_fields["car_make"], str) else merged_fields["car_make"]

                    # Add all other optional fields
                    optional_fields = [
                        "model", "year", "body_type", "min_price", "max_price",
                        "min_mileage", "max_mileage", "city", "location",
                        "fuel_type", "transmission", "color", "min_seats",
                        "max_seats", "condition"
                    ]

                    for field in optional_fields:
                        if field in merged_fields:
                            value = merged_fields[field]
                            # Convert single values to lists where appropriate
                            if field in ["model", "year", "body_type", "city", "location", "fuel_type", "transmission", "color", "condition"]:
                                if value and not isinstance(value, list):
                                    value = [value]
                            params[field] = value

                    search_params = CarSearchParams(**params)
                    logger.info(f"Executing query with params: {search_params.model_dump()}")

                    # Execute query via Query Agent's function
                    query_result = execute_car_query(**search_params.model_dump())

                    # Update response with results
                    response_data["has_results"] = query_result["status"] == "success"
                    response_data["cars"] = query_result["results"]
                    response_data["total_count"] = query_result["total_count"]

                    # Update message with query results
                    if query_result["status"] == "success" and query_result["total_count"] > 0:
                        response_data["message"] = (
                            f"{query_result['message']} "
                            f"I've found {query_result['total_count']} cars for you. "
                            f"Check them out below!"
                        )
                    elif query_result["status"] == "no_results":
                        response_data["message"] = (
                            f"I couldn't find any cars matching your criteria. "
                            f"Try adjusting your filters or let me know what else you're looking for!"
                        )
                    else:
                        response_data["message"] = query_result["message"]

                    logger.info(f"Query completed: {query_result['status']}, "
                               f"count={query_result['total_count']}")

                except Exception as query_error:
                    logger.error(f"Query execution failed: {query_error}", exc_info=True)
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
                        'model': 'gemini-2.5-flash',
                        'available': True,
                        'using_adk_sessions': True
                    },
                    'query': {
                        'available': True
                    }
                },
                'session_service': 'InMemorySessionService'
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
