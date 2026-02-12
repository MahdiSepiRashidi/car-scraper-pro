import uuid
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from apps.api.views.multi_agent_chat_views import _alt_cache_key


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    REST_FRAMEWORK={
        "DEFAULT_AUTHENTICATION_CLASSES": [],
        "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    },
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "agent-chat-tests",
        }
    }
)
class AgentChatFlowTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @patch("apps.api.views.multi_agent_chat_views.process_message")
    @patch("apps.api.views.multi_agent_chat_views._run_search_with_relaxation")
    def test_affirmative_uses_pending_alternative(self, mock_run_search, mock_process_message):
        conversation_id = str(uuid.uuid4())
        cache.set(
            _alt_cache_key(conversation_id),
            {
                "brand": "Jetour",
                "model": "T1",
                "requested_year": 2020,
                "alt_year": 2025,
                "fields": {"brand": "Jetour", "model": "T1", "year": 2025},
                "role": "buyer",
            },
            timeout=600,
        )
        mock_run_search.return_value = (
            {
                "total_active_ads": 3,
                "past_3_months_stats": {"average_price": 1, "total_listings": 1, "price_range": {"min": 1, "middle": 1, "max": 1}, "mileage_range": {"min": 1, "middle": 1, "max": 1}},
            },
            {"brand": "Jetour", "model": "T1", "year": 2025},
        )

        response = self.client.post(
            "/api/v1/agent-chat/message/",
            data={"message": "yes", "conversation_id": conversation_id},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["has_results"])
        self.assertEqual(payload["total_count"], 3)
        self.assertIn("Showing Jetour T1 2025 listings instead", payload["message"])
        self.assertIsNone(cache.get(_alt_cache_key(conversation_id)))
        mock_process_message.assert_not_called()

    @patch("apps.api.views.multi_agent_chat_views._find_alternative_years")
    @patch("apps.api.views.multi_agent_chat_views._run_search_with_relaxation")
    @patch("apps.api.views.multi_agent_chat_views.process_message")
    def test_no_results_sets_pending_alternative_prompt(
        self,
        mock_process_message,
        mock_run_search,
        mock_find_alts,
    ):
        conversation_id = str(uuid.uuid4())
        mock_process_message.return_value = {
            "message": "Got it.",
            "conversation_id": conversation_id,
            "user_role": "buyer",
            "ready_to_query": True,
            "fields": {"brand": "Jetour", "model": "T1", "year": 2020},
        }
        mock_run_search.return_value = (None, {"brand": "Jetour", "model": "T1", "year": 2020})
        mock_find_alts.return_value = [2025]

        response = self.client.post(
            "/api/v1/agent-chat/message/",
            data={"message": "t1 2020", "conversation_id": conversation_id},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertFalse(payload["has_results"])
        self.assertIn("Would you like to see those instead?", payload["message"])

        pending = cache.get(_alt_cache_key(conversation_id))
        self.assertIsInstance(pending, dict)
        self.assertEqual(pending["alt_year"], 2025)
