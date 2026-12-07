import os
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from erpnext.utilities.gemini_ai import analyze, get_dashboard_overview


class TestGeminiAI(IntegrationTestCase):
	def setUp(self):
		self.environment = patch.dict(
			os.environ,
			{"GEMINI_API_KEY": "test-gemini-key", "GEMINI_MODEL": "gemini-3.5-flash-lite"},
		)
		self.environment.start()
		self.addCleanup(self.environment.stop)
		frappe.set_user("Administrator")

	def test_non_admin_user_is_blocked(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			get_dashboard_overview()
		with self.assertRaises(frappe.PermissionError):
			analyze("Analyze sales")

	def test_missing_api_key_fails_before_request(self):
		with (
			patch.dict(os.environ, {"GEMINI_API_KEY": ""}),
			patch.dict(frappe.conf, {"gemini_api_key": ""}),
			patch("erpnext.utilities.gemini_ai.requests.post") as post,
		):
			with self.assertRaises(frappe.ValidationError):
				analyze("Analyze departments")

		post.assert_not_called()

	def test_admin_analyze_calls_gemini_and_returns_text(self):
		with patch("erpnext.utilities.gemini_ai.requests.post") as post:
			post.return_value.json.return_value = {
				"candidates": [{"content": {"parts": [{"text": "## Departmental Summary\n- All good"}]}}]
			}

			result = analyze("Give me a full departmental summary", department="All Departments")

		post.assert_called_once()
		self.assertIn("Departmental Summary", result["analysis"])
		self.assertEqual(result["model"], "gemini-3.5-flash-lite")
