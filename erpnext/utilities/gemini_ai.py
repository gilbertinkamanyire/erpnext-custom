import json
import os

import frappe
import requests
from frappe import _

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_GEMINI_MODEL = "gemma-4-26b-a4b-it"
FALLBACK_GEMMA_MODELS = ["gemma-4-26b-a4b-it", "gemma-4-31b-it", "gemini-3.5-flash-lite"]
REQUEST_TIMEOUT = 35

SYSTEM_DOCTYPES: list[tuple[str, list[str]]] = [
	("Company", ["name", "abbr", "default_currency", "country"]),
	("Department", ["name", "department_name", "parent_department", "company"]),
	(
		"Employee",
		["name", "employee_name", "department", "designation", "status", "date_of_joining"],
	),
	("Customer", ["name", "customer_name", "customer_group", "territory"]),
	("Supplier", ["name", "supplier_name", "supplier_group"]),
	("Item", ["name", "item_name", "item_group", "stock_uom", "valuation_rate", "is_stock_item"]),
	("Warehouse", ["name", "warehouse_name", "company", "is_group"]),
	("Bin", ["item_code", "warehouse", "actual_qty", "projected_qty", "stock_value"]),
	("Quotation", ["name", "party_name", "transaction_date", "grand_total", "status"]),
	(
		"Sales Order",
		["name", "customer_name", "transaction_date", "delivery_date", "grand_total", "status"],
	),
	(
		"Sales Invoice",
		[
			"name",
			"customer_name",
			"posting_date",
			"due_date",
			"grand_total",
			"outstanding_amount",
			"status",
		],
	),
	("Purchase Order", ["name", "supplier_name", "transaction_date", "grand_total", "status"]),
	(
		"Purchase Invoice",
		["name", "supplier_name", "posting_date", "grand_total", "outstanding_amount", "status"],
	),
	(
		"Payment Entry",
		["name", "payment_type", "party_type", "party_name", "paid_amount", "posting_date", "status"],
	),
	("BOM", ["name", "item", "item_name", "quantity", "total_cost", "is_active"]),
	("Work Order", ["name", "production_item", "qty", "produced_qty", "status"]),
	("Project", ["name", "project_name", "department", "status", "percent_complete", "expected_end_date"]),
	("Task", ["name", "subject", "project", "department", "status", "priority", "exp_end_date"]),
	("Issue", ["name", "subject", "customer", "status", "priority"]),
	("Lead", ["name", "lead_name", "company_name", "status", "source"]),
	# Frappe HR (hrms)
	(
		"Leave Application",
		["name", "employee_name", "leave_type", "from_date", "to_date", "status", "department"],
	),
	("Attendance", ["name", "employee_name", "attendance_date", "status", "department"]),
	("Salary Slip", ["name", "employee_name", "posting_date", "net_pay", "status", "department"]),
	("Job Opening", ["name", "job_title", "department", "status"]),
	("Expense Claim", ["name", "employee_name", "posting_date", "total_claimed_amount", "status"]),
	# Frappe Helpdesk (helpdesk)
	("HD Ticket", ["name", "subject", "status", "priority", "ticket_type", "raised_by"]),
	("HD Team", ["name", "team_name"]),
	# Frappe CRM (crm)
	("CRM Lead", ["name", "lead_name", "organization", "status", "email", "mobile_no"]),
	("CRM Deal", ["name", "organization", "deal_value", "status"]),
	("CRM Organization", ["name", "organization_name", "industry", "website"]),
	("Web Page", ["name", "title", "route", "published"]),
	("Opportunity", ["name", "party_name", "opportunity_amount", "status"]),
]


def _require_admin() -> None:
	if frappe.session.user != "Administrator":
		frappe.throw(_("Only Administrator can access Gemini AI Analysis"), frappe.PermissionError)


def _get_api_key() -> str:
	api_key = os.environ.get("GEMINI_API_KEY") or frappe.conf.get("gemini_api_key")
	if not api_key:
		frappe.throw(_("Set GEMINI_API_KEY in environment or site_config.json to enable Gemini AI"))
	return api_key


def _get_model() -> str:
	return os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL


def _safe_get_all(
	doctype: str,
	fields: list[str],
	filters: dict | None = None,
	limit: int = 30,
) -> list[dict]:
	if not frappe.db.table_exists(doctype):
		return []
	try:
		meta = frappe.get_meta(doctype)
		valid_fields = [f for f in fields if f == "name" or meta.has_field(f)]
		if not valid_fields:
			valid_fields = ["name"]
		return frappe.get_all(
			doctype,
			fields=valid_fields,
			filters=filters or {},
			order_by="modified desc",
			limit_page_length=limit,
			ignore_permissions=True,
		)
	except Exception:
		return []


def _safe_count(doctype: str, filters: dict | None = None) -> int:
	if not frappe.db.table_exists(doctype):
		return 0
	try:
		return int(frappe.db.count(doctype, filters=filters or {}))
	except Exception:
		return 0


def _collect_system_context(department: str | None = None, focus_doctype: str | None = None) -> dict:
	dept_filter = department if department and department != "All Departments" else None

	counts = {doctype: _safe_count(doctype) for doctype, _ in SYSTEM_DOCTYPES}
	records: dict[str, list[dict]] = {}

	for doctype, fields in SYSTEM_DOCTYPES:
		filters = None
		if dept_filter and doctype in ("Employee", "Project", "Task"):
			meta = frappe.get_meta(doctype) if frappe.db.table_exists(doctype) else None
			if meta and meta.has_field("department"):
				filters = {"department": dept_filter}
		rows = _safe_get_all(doctype, fields, filters=filters, limit=25)
		if rows:
			records[doctype] = rows

	if focus_doctype and focus_doctype not in records and frappe.db.table_exists(focus_doctype):
		meta = frappe.get_meta(focus_doctype)
		default_fields = ["name", "status", "modified"]
		for df in meta.fields[:8]:
			if df.fieldname and df.fieldtype not in ("Table", "HTML", "Section Break", "Column Break"):
				default_fields.append(df.fieldname)
		records[focus_doctype] = _safe_get_all(focus_doctype, list(dict.fromkeys(default_fields)), limit=40)

	# Financial & Inventory rollups
	sales_total = sum(float(r.get("grand_total") or 0) for r in records.get("Sales Invoice", []))
	sales_outstanding = sum(float(r.get("outstanding_amount") or 0) for r in records.get("Sales Invoice", []))
	purchase_total = sum(float(r.get("grand_total") or 0) for r in records.get("Purchase Invoice", []))
	stock_value = sum(float(r.get("stock_value") or 0) for r in records.get("Bin", []))

	return {
		"selected_department": department or "All Departments",
		"focus_doctype": focus_doctype or "",
		"system_counts": counts,
		"financial_and_stock_summary": {
			"recent_sales_invoiced": sales_total,
			"recent_sales_outstanding": sales_outstanding,
			"recent_purchase_invoiced": purchase_total,
			"stock_value_snapshot": stock_value,
		},
		"records": records,
	}


@frappe.whitelist()
def get_dashboard_overview() -> dict:
	_require_admin()
	departments = [
		d["name"] for d in _safe_get_all("Department", ["name"], limit=100)
	]
	return {
		"departments": ["All Departments", *departments],
		"doctypes": [dt for dt, _ in SYSTEM_DOCTYPES],
		"counts": {dt: _safe_count(dt) for dt, _ in SYSTEM_DOCTYPES},
		"model": _get_model(),
	}


@frappe.whitelist()
def analyze(
	prompt: str,
	department: str = "All Departments",
	doctype: str | None = None,
) -> dict:
	_require_admin()
	clean_prompt = (prompt or "").strip()
	if not clean_prompt:
		frappe.throw(_("Please enter an analysis prompt"))

	api_key = _get_api_key()
	model = _get_model()
	context = _collect_system_context(department=department, focus_doctype=doctype)

	system_instruction = (
		"You are Zureka AI, the executive ERPNext analyst for Zureka Solutions Limited. "
		"You have full read-only visibility into all departments, HR, finance, sales, purchasing, "
		"inventory, manufacturing, projects, and support data provided in the JSON context. "
		"Answer the Administrator's prompt accurately using the provided live data, highlight risks, "
		"anomalies, KPIs, and concrete recommendations, and format your response cleanly with headings "
		"and bullet points. Never fabricate figures not present in the context."
	)

	user_payload = (
		f"{system_instruction}\n\n"
		f"Administrator Prompt: {clean_prompt}\n"
		f"Department Scope: {department}\n"
		f"Focus DocType: {doctype or 'All'}\n\n"
		f"Live System Data (JSON):\n{json.dumps(context, default=str)}"
	)

	models_to_try = [model] + [m for m in FALLBACK_GEMMA_MODELS if m != model]
	data = None
	used_model = model
	last_error = None

	for candidate_model in models_to_try:
		url = f"{GEMINI_API_BASE}/{candidate_model}:generateContent"
		try:
			response = requests.post(
				url,
				params={"key": api_key},
				json={
					"contents": [{"role": "user", "parts": [{"text": user_payload}]}],
					"generationConfig": {"temperature": 0.2, "maxOutputTokens": 2048},
				},
				timeout=REQUEST_TIMEOUT,
			)
			if response.status_code in (429, 503):
				last_error = f"{response.status_code} {response.reason}"
				continue
			response.raise_for_status()
			data = response.json()
			used_model = candidate_model
			break
		except requests.RequestException as exc:
			last_error = str(exc)
			continue

	if data is None:
		frappe.throw(
			_("Gemma AI service is temporarily unavailable: {0}").format(last_error or "Unknown error")
		)

	candidates = data.get("candidates") or []
	parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
	analysis_text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
	if not analysis_text:
		frappe.throw(_("Gemma returned an empty response"))

	return {
		"analysis": analysis_text,
		"department": department,
		"doctype": doctype or "",
		"model": used_model,
		"counts": context["system_counts"],
	}
