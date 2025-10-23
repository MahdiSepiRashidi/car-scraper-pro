"""
Chat API endpoint.
"""
import logging
import uuid
from rest_framework import viewsets, status
from rest_framework.decorators import action, permission_classes
from rest_framework.response import Response
from django.conf import settings
from rest_framework.permissions import AllowAny
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from apps.api.llm_client import GeminiClient
from apps.api.chat_agent import ChatAgent
from apps.api.car_repository import DjangoCarRepository
from apps.api.serializers import (
    ChatMessageRequestSerializer,
    ChatMessageResponseSerializer
)

logger = logging.getLogger(__name__)


@method_decorator(csrf_exempt, name='dispatch')
class ChatViewSet(viewsets.ViewSet):
    """Conversational AI for car search."""
    
    _agent = None
    
    @classmethod
    def get_agent(cls):
        """Get or create agent instance."""
        if cls._agent is None:
            try:
                api_key = getattr(settings, 'GEMINI_API_KEY', None)
                model = getattr(settings, 'GEMINI_MODEL', 'gemma-3-27b-it')
                
                llm = GeminiClient(api_key=api_key, model_name=model)
                repo = DjangoCarRepository()
                cls._agent = ChatAgent(llm_client=llm, car_repo=repo)
                
                logger.info(f"Chat agent initialized: {model}")
            except Exception as e:
                logger.error(f"Agent init failed: {e}", exc_info=True)
                raise
        
        return cls._agent
    
    @action(detail=False, methods=['post'], url_path='message',permission_classes=[AllowAny])
    def send_message(self, request):
        """Send message to agent."""
        serializer = ChatMessageRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {'error': 'Invalid request', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        message = serializer.validated_data['message']
        conversation_id = serializer.validated_data.get('conversation_id') or uuid.uuid4()
        
        try:
            agent = self.get_agent()
            response = agent.chat(message, str(conversation_id))
            
            response_data = {
                'message': response.message,
                'conversation_id': conversation_id,
                'has_results': response.has_results,
                'cars': response.cars,
                'total_count': response.total_count
            }
            
            return Response(response_data, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.error(f"Chat error: {e}", exc_info=True)
            return Response(
                {'error': 'Failed to process message'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'], url_path='health')
    def health(self, request):
        """Check agent health."""
        try:
            agent = self.get_agent()
            return Response({
                'status': 'healthy',
                'model': agent.llm.model_name,
                'available': True
            })
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return Response({
                'status': 'unhealthy',
                'available': False,
                'error': str(e)
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
