import os
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from erpnext.communication.pandora_sms import (
	DEFAULT_PANDORA_SMS_SENDER_ID,
	PANDORA_SMS_URL,
	send_sms,
)


class TestPandoraSMS(IntegrationTestCase):
	def setUp(self):
		self.environment = patch.dict(
			os.environ,
			{
				"PANDORA_SMS_USERNAME": "test-user",
				"PANDORA_SMS_PASSWORD": "test-password",
			},
		)
		self.environment.start()
		self.addCleanup(self.environment.stop)

	def test_sends_form_encoded_request_and_logs_success(self):
		with (
			patch("erpnext.communication.pandora_sms.requests.post") as post,
			patch("erpnext.communication.pandora_sms.create_sms_log") as create_sms_log,
		):
			post.return_value.json.return_value = {"success": True, "message": "sent"}

			send_sms(["+256 700 123 456"], "Test message", success_msg=False)

		post.assert_called_once_with(
			PANDORA_SMS_URL,
			data={
				"username": "test-user",
				"password": "test-password",
				"sender_id": DEFAULT_PANDORA_SMS_SENDER_ID,
				"number": "+256700123456",
				"message": "Test message",
				"message_type": "non_customised",
				"message_category": "bulk",
			},
			timeout=15,
		)
		create_sms_log.assert_called_once()

	def test_provider_json_failure_is_not_reported_as_success(self):
		with (
			patch("erpnext.communication.pandora_sms.requests.post") as post,
			patch("erpnext.communication.pandora_sms.create_sms_log") as create_sms_log,
		):
			post.return_value.json.return_value = {
				"success": False,
				"error_message": "rejected",
			}

			with self.assertRaises(frappe.ValidationError):
				send_sms(["256700123456"], "Test message", success_msg=False)

		create_sms_log.assert_not_called()

	def test_missing_credentials_fail_before_request(self):
		with (
			patch.dict(
				os.environ,
				{
					"PANDORA_SMS_USERNAME": "",
					"PANDORA_SMS_PASSWORD": "",
				},
			),
			patch("erpnext.communication.pandora_sms.requests.post") as post,
		):
			with self.assertRaises(frappe.ValidationError):
				send_sms(["256700123456"], "Test message")

		post.assert_not_called()

	def test_rejects_messages_over_provider_limit(self):
		with patch("erpnext.communication.pandora_sms.requests.post") as post:
			with self.assertRaises(frappe.ValidationError):
				send_sms(["256700123456"], "x" * 161)

		post.assert_not_called()
