import uuid
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from apps.api.views.multi_agent_chat_views import _alt_cache_key, _model_similarity_score


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SECURE_SSL_REDIRECT=False,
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
    @patch("apps.api.views.multi_agent_chat_views._find_brand_model_options")
    @patch("apps.api.views.multi_agent_chat_views._run_search_with_relaxation")
    @patch("apps.api.views.multi_agent_chat_views.process_message")
    def test_no_results_sets_pending_alternative_prompt(
        self,
        mock_process_message,
        mock_run_search,
        mock_find_model_options,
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
        mock_find_model_options.return_value = []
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

    @patch("apps.api.views.multi_agent_chat_views.process_message")
    @patch("apps.api.views.multi_agent_chat_views._run_search_with_relaxation")
    @patch("apps.api.views.multi_agent_chat_views._find_brand_model_options")
    def test_exact_miss_returns_model_options(self, mock_find_model_options, mock_run_search, mock_process_message):
        conversation_id = str(uuid.uuid4())
        mock_process_message.return_value = {
            "message": "Got it.",
            "conversation_id": conversation_id,
            "user_role": "buyer",
            "ready_to_query": True,
            "fields": {"brand": "Mercedes-Benz", "model": "S400", "year": 2022},
        }
        mock_run_search.return_value = (None, {"brand": "Mercedes-Benz", "model": "S400", "year": 2022})
        mock_find_model_options.return_value = [
            {"model": "S-Class", "count": 7},
            {"model": "S 450", "count": 4},
        ]

        response = self.client.post(
            "/api/v1/agent-chat/message/",
            data={"message": "s400", "conversation_id": conversation_id},
            content_type="application/json",
        )
        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(payload["has_results"])
        self.assertIn("We do have S-Class (7), S 450 (4)", payload["message"])

        pending = cache.get(_alt_cache_key(conversation_id))
        self.assertEqual(pending["kind"], "model")
        self.assertEqual(pending["requested_model"], "S400")

    @patch("apps.api.views.multi_agent_chat_views.process_message")
    @patch("apps.api.views.multi_agent_chat_views._run_search_with_relaxation")
    def test_flexible_turn_accepts_pending_model_options(self, mock_run_search, mock_process_message):
        conversation_id = str(uuid.uuid4())
        cache.set(
            _alt_cache_key(conversation_id),
            {
                "kind": "model",
                "brand": "Mercedes-Benz",
                "requested_model": "S400",
                "fields": {"brand": "Mercedes-Benz"},
                "model_options": [
                    {"model": "S-Class", "count": 8},
                    {"model": "S 450", "count": 5},
                ],
                "role": "buyer",
            },
            timeout=600,
        )
        mock_run_search.return_value = (
            {
                "total_active_ads": 8,
                "past_3_months_stats": {"average_price": 1, "total_listings": 1, "price_range": {"min": 1, "middle": 1, "max": 1}, "mileage_range": {"min": 1, "middle": 1, "max": 1}},
            },
            {"brand": "Mercedes-Benz", "model": "S-Class"},
        )

        response = self.client.post(
            "/api/v1/agent-chat/message/",
            data={"message": "doesn't matter", "conversation_id": conversation_id},
            content_type="application/json",
        )
        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(payload["has_results"])
        self.assertEqual(payload["total_count"], 8)
        self.assertIn("Showing Mercedes-Benz S-Class listings now", payload["message"])
        self.assertIsNone(cache.get(_alt_cache_key(conversation_id)))
        mock_process_message.assert_not_called()

    @patch("apps.api.views.multi_agent_chat_views._find_brand_model_options")
    @patch("apps.api.views.multi_agent_chat_views._run_search_with_relaxation")
    @patch("apps.api.views.multi_agent_chat_views._normalize_fields_for_search")
    @patch("apps.api.views.multi_agent_chat_views.process_message")
    def test_model_list_intent_returns_available_models(
        self,
        mock_process_message,
        mock_normalize_fields,
        mock_run_search,
        mock_find_model_options,
    ):
        conversation_id = str(uuid.uuid4())
        mock_process_message.return_value = {
            "message": "Sure.",
            "conversation_id": conversation_id,
            "user_role": "buyer",
            "ready_to_query": False,
            "fields": {"brand": "Mercedes-Benz"},
        }
        mock_normalize_fields.return_value = {"brand": "Mercedes-Benz"}
        mock_run_search.return_value = (None, {"brand": "Mercedes-Benz"})
        mock_find_model_options.return_value = [
            {"model": "S-Class", "count": 7},
            {"model": "E-Class", "count": 12},
        ]

        response = self.client.post(
            "/api/v1/agent-chat/message/",
            data={"message": "what benz models do you have available", "conversation_id": conversation_id},
            content_type="application/json",
        )
        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(payload["has_results"])
        self.assertIn("Available Mercedes-Benz models in Muscat", payload["message"])
        self.assertIn("S-Class (7)", payload["message"])
        self.assertIn("E-Class (12)", payload["message"])

    def test_s_class_token_ranks_s_family_over_other_letters(self):
        s_score = _model_similarity_score("s-class", "Mercedes S")
        e_score = _model_similarity_score("s-class", "Mercedes E")
        self.assertGreater(s_score, e_score)

    @patch("apps.api.views.multi_agent_chat_views._run_search_with_relaxation")
    @patch("apps.api.views.multi_agent_chat_views._normalize_fields_for_search")
    @patch("apps.api.views.multi_agent_chat_views.process_message")
    def test_not_ready_brand_model_returns_results_without_year(
        self,
        mock_process_message,
        mock_normalize_fields,
        mock_run_search,
    ):
        conversation_id = str(uuid.uuid4())
        mock_process_message.return_value = {
            "message": "Please tell me the year.",
            "conversation_id": conversation_id,
            "user_role": "buyer",
            "ready_to_query": False,
            "fields": {"brand": "BMW", "model": "X5"},
        }
        mock_normalize_fields.return_value = {"brand": "BMW", "model": "X5"}
        mock_run_search.return_value = (
            {
                "total_active_ads": 11,
                "past_3_months_stats": {"average_price": 1, "total_listings": 1, "price_range": {"min": 1, "middle": 1, "max": 1}, "mileage_range": {"min": 1, "middle": 1, "max": 1}},
            },
            {"brand": "BMW", "model": "X5"},
        )

        response = self.client.post(
            "/api/v1/agent-chat/message/",
            data={"message": "x5", "conversation_id": conversation_id},
            content_type="application/json",
        )
        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(payload["has_results"])
        self.assertIn("I found 11 BMW X5 listings in Muscat.", payload["message"])

    @patch("apps.api.views.multi_agent_chat_views._run_search_with_relaxation")
    @patch("apps.api.views.multi_agent_chat_views._normalize_fields_for_search")
    @patch("apps.api.views.multi_agent_chat_views.process_message")
    def test_any_year_phrase_forces_yearless_search(
        self,
        mock_process_message,
        mock_normalize_fields,
        mock_run_search,
    ):
        conversation_id = str(uuid.uuid4())
        mock_process_message.return_value = {
            "message": "What year do you want?",
            "conversation_id": conversation_id,
            "user_role": "buyer",
            "ready_to_query": False,
            "fields": {"brand": "Mercedes-Benz", "model": "S", "year": 2014},
        }
        mock_normalize_fields.return_value = {"brand": "Mercedes-Benz", "model": "S", "year": 2014}
        mock_run_search.return_value = (
            {
                "total_active_ads": 124,
                "past_3_months_stats": {"average_price": 1, "total_listings": 1, "price_range": {"min": 1, "middle": 1, "max": 1}, "mileage_range": {"min": 1, "middle": 1, "max": 1}},
            },
            {"brand": "Mercedes-Benz", "model": "S"},
        )

        response = self.client.post(
            "/api/v1/agent-chat/message/",
            data={"message": "any year doesn't matter", "conversation_id": conversation_id},
            content_type="application/json",
        )
        payload = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(payload["has_results"])
        self.assertIn("Mercedes-Benz S listings", payload["message"])
