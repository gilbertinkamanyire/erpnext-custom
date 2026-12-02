import os
from email.message import EmailMessage
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from erpnext.communication.mailjet_email import MAILJET_SEND_URL, send_email


class TestMailjetEmail(IntegrationTestCase):
	def setUp(self):
		self.environment = patch.dict(
			os.environ,
			{
				"MAILJET_API_KEY": "test-api-key",
				"MAILJET_SECRET_KEY": "test-secret-key",
				"MAILJET_SENDER_EMAIL": "sender@example.com",
			},
		)
		self.environment.start()
		self.addCleanup(self.environment.stop)

	def test_sends_mailjet_v31_payload(self):
		msg = EmailMessage()
		msg["Subject"] = "Invoice #001"
		msg["From"] = "sender@example.com"
		msg["To"] = "customer@example.com"
		msg.set_content("Plain body")
		msg.add_alternative("<p>HTML body</p>", subtype="html")

		with patch("erpnext.communication.mailjet_email.requests.post") as post:
			post.return_value.json.return_value = {"Messages": [{"Status": "success"}]}
			send_email(None, "ERPNext <ignored@example.com>", "customer@example.com", msg.as_bytes())

		post.assert_called_once_with(
			MAILJET_SEND_URL,
			auth=("test-api-key", "test-secret-key"),
			json={
				"Messages": [
					{
						"From": {"Email": "sender@example.com", "Name": "ERPNext"},
						"To": [{"Email": "customer@example.com"}],
						"Subject": "Invoice #001",
						"TextPart": "Plain body",
						"HTMLPart": "<p>HTML body</p>",
					}
				]
			},
			timeout=15,
		)

	def test_missing_credentials_fail_before_request(self):
		with (
			patch.dict(os.environ, {"MAILJET_API_KEY": "", "MAILJET_SECRET_KEY": ""}),
			patch("erpnext.communication.mailjet_email.requests.post") as post,
		):
			with self.assertRaises(frappe.ValidationError):
				send_email(None, "sender@example.com", "customer@example.com", b"Subject: Hi\n\nBody")

		post.assert_not_called()
