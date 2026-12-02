import json
import os

import frappe
import requests
from frappe import _
from frappe.core.doctype.sms_settings.sms_settings import (
	create_sms_log,
	validate_receiver_nos,
)

PANDORA_SMS_URL = "https://www.sms.thepandoranetworks.com/API/send_sms/"
REQUEST_TIMEOUT = 15
MAX_MESSAGE_LENGTH = 160
DEFAULT_PANDORA_SMS_SENDER_ID = "Zureka Solutions"


def send_sms(
	receiver_list: str | list[str],
	msg: str,
	sender_name: str = "",
	success_msg: bool = True,
) -> None:
	settings = {
		"username": os.environ.get("PANDORA_SMS_USERNAME"),
		"password": os.environ.get("PANDORA_SMS_PASSWORD"),
		"sender_id": os.environ.get("PANDORA_SMS_SENDER_ID") or DEFAULT_PANDORA_SMS_SENDER_ID,
	}
	missing_settings = [name for name, value in settings.items() if not value]
	if missing_settings:
		frappe.throw(
			_("Set these environment variables to enable Pandora SMS: {0}").format(
				", ".join(f"PANDORA_SMS_{name.upper()}" for name in missing_settings)
			)
		)

	if isinstance(receiver_list, str):
		try:
			receiver_list = json.loads(receiver_list)
		except json.JSONDecodeError:
			receiver_list = [receiver_list]
		if not isinstance(receiver_list, list):
			receiver_list = [receiver_list]

	if not all(isinstance(number, str) for number in receiver_list):
		frappe.throw(_("Receiver numbers must be strings"))

	receiver_list = validate_receiver_nos(receiver_list)
	message = frappe.safe_decode(msg)
	if not message:
		frappe.throw(_("Please enter a message before sending"))
	if len(message) > MAX_MESSAGE_LENGTH:
		frappe.throw(_("Pandora SMS messages cannot exceed {0} characters").format(MAX_MESSAGE_LENGTH))

	sent_numbers = []
	failed_numbers = []
	for number in receiver_list:
		params = {
			"username": settings["username"],
			"password": settings["password"],
			"sender_id": settings["sender_id"],
			"number": number,
			"message": message,
			"message_type": "non_customised",
			"message_category": "bulk",
		}
		try:
			response = requests.post(PANDORA_SMS_URL, data=params, timeout=REQUEST_TIMEOUT)
			response.raise_for_status()
			result = response.json()
		except (requests.RequestException, ValueError):
			failed_numbers.append(number)
			continue

		if isinstance(result, dict) and result.get("success") is True:
			sent_numbers.append(number)
		else:
			failed_numbers.append(number)

	if sent_numbers:
		create_sms_log(
			{"message": message.encode("utf-8"), "receiver_list": receiver_list},
			sent_numbers,
		)
		if success_msg:
			frappe.msgprint(_("SMS sent successfully"))

	if failed_numbers:
		failed_message = _("SMS could not be sent to {0}").format(", ".join(failed_numbers))
		if not sent_numbers:
			frappe.throw(failed_message)
		frappe.msgprint(failed_message, indicator="red")
