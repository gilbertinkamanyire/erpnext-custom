import base64
import os
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr

import frappe
import requests
from frappe import _

MAILJET_SEND_URL = "https://api.mailjet.com/v3.1/send"
REQUEST_TIMEOUT = 15


def _extract_email_parts(raw_message: bytes | str) -> dict:
	raw_bytes = raw_message.encode("utf-8") if isinstance(raw_message, str) else raw_message
	parsed = BytesParser(policy=policy.default).parsebytes(raw_bytes)

	subject = parsed.get("Subject") or ""
	text_parts: list[str] = []
	html_parts: list[str] = []
	attachments: list[dict] = []

	if parsed.is_multipart():
		for part in parsed.walk():
			if part.is_multipart():
				continue
			disposition = (part.get_content_disposition() or "").lower()
			content_type = part.get_content_type()
			if disposition == "attachment":
				payload = part.get_payload(decode=True) or b""
				attachments.append(
					{
						"ContentType": content_type,
						"Filename": part.get_filename() or "attachment",
						"Base64Content": base64.b64encode(payload).decode("ascii"),
					}
				)
			elif content_type == "text/plain":
				text_parts.append(part.get_content())
			elif content_type == "text/html":
				html_parts.append(part.get_content())
	else:
		content_type = parsed.get_content_type()
		content = parsed.get_content()
		if content_type == "text/html":
			html_parts.append(content)
		else:
			text_parts.append(content)

	return {
		"subject": subject,
		"text": "\n".join(text_parts).strip(),
		"html": "\n".join(html_parts).strip(),
		"attachments": attachments,
	}


def send_email(email_queue, sender: str, recipient: str, message: bytes | str) -> None:
	api_key = os.environ.get("MAILJET_API_KEY")
	secret_key = os.environ.get("MAILJET_SECRET_KEY")
	default_sender = os.environ.get("MAILJET_SENDER_EMAIL")

	missing = [
		name
		for name, value in (
			("MAILJET_API_KEY", api_key),
			("MAILJET_SECRET_KEY", secret_key),
		)
		if not value
	]
	if missing:
		frappe.throw(
			_("Set these environment variables to enable Mailjet email: {0}").format(", ".join(missing))
		)

	sender_name, sender_email = parseaddr(sender or "")
	if default_sender:
		sender_email = default_sender
	if not sender_email:
		frappe.throw(_("Missing sender email for Mailjet"))

	_recipient_name, recipient_email = parseaddr(recipient or "")
	recipient_email = recipient_email or recipient
	if not recipient_email:
		frappe.throw(_("Missing recipient email for Mailjet"))

	parts = _extract_email_parts(message)
	mail_payload: dict = {
		"From": {"Email": sender_email, **({"Name": sender_name} if sender_name else {})},
		"To": [{"Email": recipient_email}],
		"Subject": parts["subject"],
	}
	if parts["text"]:
		mail_payload["TextPart"] = parts["text"]
	if parts["html"]:
		mail_payload["HTMLPart"] = parts["html"]
	if not parts["text"] and not parts["html"]:
		mail_payload["TextPart"] = ""
	if parts["attachments"]:
		mail_payload["Attachments"] = parts["attachments"]

	response = requests.post(
		MAILJET_SEND_URL,
		auth=(api_key, secret_key),
		json={"Messages": [mail_payload]},
		timeout=REQUEST_TIMEOUT,
	)
	response.raise_for_status()
	result = response.json()
	messages = result.get("Messages") if isinstance(result, dict) else None
	if not messages or messages[0].get("Status") != "success":
		frappe.throw(_("Mailjet failed to send email: {0}").format(result))
