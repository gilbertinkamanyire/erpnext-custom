import frappe
from frappe.utils import add_days, today


def _ensure_company() -> tuple[str, str]:
	existing = frappe.get_all("Company", fields=["name", "abbr"], limit=1)
	if existing:
		return existing[0]["name"], existing[0]["abbr"]

	doc = frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": "Zureka Solutions Limited",
			"abbr": "ZSL",
			"default_currency": "USD",
			"country": "Uganda",
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name, doc.abbr


def _ensure_department(dept_name: str, company: str) -> str:
	full_name = frappe.db.get_value("Department", {"department_name": dept_name, "company": company}, "name")
	if full_name:
		return full_name
	doc = frappe.get_doc(
		{
			"doctype": "Department",
			"department_name": dept_name,
			"company": company,
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def _ensure_designation(title: str) -> str:
	if not frappe.db.exists("Designation", title):
		frappe.get_doc({"doctype": "Designation", "designation_name": title}).insert(ignore_permissions=True)
	return title


def _ensure_employee(first_name: str, last_name: str, department: str, designation: str, company: str) -> None:
	full_name = f"{first_name} {last_name}"
	if frappe.db.exists("Employee", {"employee_name": full_name}):
		return
	_ensure_designation(designation)
	frappe.get_doc(
		{
			"doctype": "Employee",
			"first_name": first_name,
			"last_name": last_name,
			"gender": "Male",
			"date_of_birth": "1992-05-15",
			"date_of_joining": add_days(today(), -180),
			"department": department,
			"designation": designation,
			"company": company,
			"status": "Active",
		}
	).insert(ignore_permissions=True)


def _ensure_customer(name: str) -> str:
	if frappe.db.exists("Customer", name):
		return name
	frappe.get_doc(
		{
			"doctype": "Customer",
			"customer_name": name,
			"customer_type": "Company",
		}
	).insert(ignore_permissions=True)
	return name


def _ensure_supplier(name: str) -> str:
	if frappe.db.exists("Supplier", name):
		return name
	frappe.get_doc(
		{
			"doctype": "Supplier",
			"supplier_name": name,
			"supplier_type": "Company",
		}
	).insert(ignore_permissions=True)
	return name


def _ensure_item(code: str, item_name: str, is_stock_item: int, rate: float) -> str:
	if frappe.db.exists("Item", code):
		return code
	group = frappe.db.get_value("Item Group", {"is_group": 0}, "name") or "All Item Groups"
	uom = "Nos" if frappe.db.exists("UOM", "Nos") else "Unit"
	frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": code,
			"item_name": item_name,
			"item_group": group,
			"stock_uom": uom,
			"is_stock_item": is_stock_item,
			"standard_rate": rate,
			"valuation_rate": round(rate * 0.65, 2),
		}
	).insert(ignore_permissions=True)
	return code


@frappe.whitelist()
def seed_demo_data() -> dict:
	if frappe.session.user != "Administrator":
		frappe.throw("Only Administrator can seed demo data", frappe.PermissionError)

	company, abbr = _ensure_company()

	departments = {
		"Finance": _ensure_department("Finance", company),
		"Sales & Marketing": _ensure_department("Sales & Marketing", company),
		"Procurement & Stock": _ensure_department("Procurement & Stock", company),
		"Manufacturing": _ensure_department("Manufacturing", company),
		"Human Resources": _ensure_department("Human Resources", company),
		"IT & Support": _ensure_department("IT & Support", company),
	}

	employees = [
		("Grace", "Namukasa", departments["Finance"], "Finance Manager"),
		("David", "Okello", departments["Sales & Marketing"], "Sales Executive"),
		("Sarah", "Katushabe", departments["Procurement & Stock"], "Procurement Officer"),
		("Peter", "Mugisha", departments["Manufacturing"], "Production Lead"),
		("Faith", "Achieng", departments["Human Resources"], "HR Manager"),
		("Gilbert", "Tinkamanyire", departments["IT & Support"], "Systems Architect"),
	]
	for first, last, dept, desig in employees:
		_ensure_employee(first, last, dept, desig, company)

	customers = [
		_ensure_customer("Kampala Retail Hub"),
		_ensure_customer("Nile Logistics Ltd"),
		_ensure_customer("East Africa Medical"),
	]
	suppliers = [
		_ensure_supplier("Apex Tech Distributors"),
		_ensure_supplier("Savannah Packaging"),
	]

	items = [
		_ensure_item("ZRK-POS-001", "POS Terminal Pro", 1, 450.0),
		_ensure_item("ZRK-RTR-002", "Industrial Router X1", 1, 220.0),
		_ensure_item("ZRK-PPR-003", "Thermal Receipt Paper Box", 1, 35.0),
		_ensure_item("ZRK-SRV-004", "ERP Implementation Package", 0, 2500.0),
	]

	warehouse = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")
	if warehouse and not frappe.db.exists("Stock Entry", {"company": company, "docstatus": 1}):
		se = frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"company": company,
				"items": [
					{"item_code": "ZRK-POS-001", "t_warehouse": warehouse, "qty": 25, "basic_rate": 290.0},
					{"item_code": "ZRK-RTR-002", "t_warehouse": warehouse, "qty": 12, "basic_rate": 140.0},
					{"item_code": "ZRK-PPR-003", "t_warehouse": warehouse, "qty": 4, "basic_rate": 20.0},
				],
			}
		)
		se.insert(ignore_permissions=True)
		se.submit()

	if not frappe.db.exists("Sales Order", {"company": company}):
		so = frappe.get_doc(
			{
				"doctype": "Sales Order",
				"customer": customers[0],
				"company": company,
				"transaction_date": add_days(today(), -10),
				"delivery_date": add_days(today(), 5),
				"items": [
					{"item_code": "ZRK-POS-001", "qty": 5, "rate": 450.0},
					{"item_code": "ZRK-SRV-004", "qty": 1, "rate": 2500.0},
				],
			}
		)
		so.insert(ignore_permissions=True)
		so.submit()

	if not frappe.db.exists("Sales Invoice", {"company": company}):
		for idx, (cust, item_code, qty, rate, days_ago) in enumerate(
			[
				(customers[0], "ZRK-SRV-004", 1, 2500.0, 20),
				(customers[1], "ZRK-RTR-002", 6, 220.0, 5),
				(customers[2], "ZRK-POS-001", 4, 450.0, 35),
			]
		):
			si = frappe.get_doc(
				{
					"doctype": "Sales Invoice",
					"customer": cust,
					"company": company,
					"set_posting_time": 1,
					"posting_date": add_days(today(), -days_ago),
					"due_date": add_days(today(), -days_ago + 14),
					"items": [{"item_code": item_code, "qty": qty, "rate": rate}],
				}
			)
			si.insert(ignore_permissions=True)
			si.submit()

	if not frappe.db.exists("Purchase Order", {"company": company}):
		po = frappe.get_doc(
			{
				"doctype": "Purchase Order",
				"supplier": suppliers[0],
				"company": company,
				"transaction_date": add_days(today(), -3),
				"schedule_date": add_days(today(), 7),
				"items": [
					{"item_code": "ZRK-PPR-003", "qty": 50, "rate": 20.0},
					{"item_code": "ZRK-RTR-002", "qty": 10, "rate": 140.0},
				],
			}
		)
		po.insert(ignore_permissions=True)
		po.submit()

	for proj_name, dept, pct in [
		("ERP Rollout - Kampala Retail", departments["IT & Support"], 75),
		("Q4 Inventory Optimization", departments["Procurement & Stock"], 45),
		("Automated Billing Pipeline", departments["Finance"], 90),
	]:
		if not frappe.db.exists("Project", {"project_name": proj_name}):
			frappe.get_doc(
				{
					"doctype": "Project",
					"project_name": proj_name,
					"company": company,
					"department": dept,
					"status": "Open",
					"percent_complete": pct,
					"expected_end_date": add_days(today(), 21),
				}
			).insert(ignore_permissions=True)

	for subj, cust, prio in [
		("POS sync latency at Kampala branch", customers[0], "High"),
		("Request custom tax invoice template", customers[1], "Medium"),
	]:
		if not frappe.db.exists("Issue", {"subject": subj}):
			frappe.get_doc(
				{
					"doctype": "Issue",
					"subject": subj,
					"customer": cust,
					"priority": prio,
					"status": "Open",
				}
			).insert(ignore_permissions=True)

	# Frappe HR (hrms) demo records if installed
	emp_ids = frappe.get_all("Employee", filters={"company": company}, pluck="name", limit=6)
	if frappe.db.exists("DocType", "Attendance"):
		for emp_id in emp_ids[:4]:
			if not frappe.db.exists("Attendance", {"employee": emp_id, "attendance_date": today()}):
				try:
					att = frappe.get_doc(
						{
							"doctype": "Attendance",
							"employee": emp_id,
							"attendance_date": today(),
							"status": "Present",
							"company": company,
						}
					)
					att.insert(ignore_permissions=True)
					att.submit()
				except Exception:
					pass

	if frappe.db.exists("DocType", "Leave Application"):
		leave_type = frappe.db.get_value("Leave Type", {}, "name")
		if leave_type and emp_ids and not frappe.db.exists("Leave Application", {"employee": emp_ids[0]}):
			try:
				frappe.get_doc(
					{
						"doctype": "Leave Application",
						"employee": emp_ids[0],
						"company": company,
						"leave_type": leave_type,
						"from_date": add_days(today(), 10),
						"to_date": add_days(today(), 12),
						"description": "Scheduled annual leave",
					}
				).insert(ignore_permissions=True)
			except Exception:
				pass

	# Frappe Helpdesk (helpdesk) demo tickets if installed
	if frappe.db.exists("DocType", "HD Ticket"):
		for subj, desc in [
			("Onboarding support for new POS terminals", "Customer requests assistance configuring 5 POS terminals."),
			("Invoice PDF branding alignment", "Check Zureka Navy & Gold header on printed Sales Invoices."),
		]:
			if not frappe.db.exists("HD Ticket", {"subject": subj}):
				try:
					frappe.get_doc(
						{
							"doctype": "HD Ticket",
							"subject": subj,
							"description": desc,
							"raised_by": "info@zurekasolutions.com",
						}
					).insert(ignore_permissions=True)
				except Exception:
					pass

	# Frappe Builder / CMS demo web page if installed
	if frappe.db.exists("DocType", "Web Page") and not frappe.db.exists("Web Page", {"route": "zureka-hub"}):
		try:
			frappe.get_doc(
				{
					"doctype": "Web Page",
					"title": "Zureka Axis Hub",
					"route": "zureka-hub",
					"published": 1,
					"content_type": "HTML",
					"main_section_html": (
						"<section style='padding:32px;background:#111c30;color:#fff;border-radius:12px;'>"
						"<h1 style='color:#c9a23f;'>Zureka Solutions Limited — Unified Axis</h1>"
						"<p>Connected ERPNext, Frappe HR, Helpdesk, and Builder CMS.</p>"
						"<p><a href='/app' style='color:#c9a23f;'>ERP Desk</a> | "
						"<a href='/hrms' style='color:#c9a23f;'>HR Portal</a> | "
						"<a href='/helpdesk' style='color:#c9a23f;'>Helpdesk</a> | "
						"<a href='/builder' style='color:#c9a23f;'>Builder CMS</a></p>"
						"</section>"
					),
				}
			).insert(ignore_permissions=True)
		except Exception:
			pass

	frappe.db.commit()
	return {
		"company": company,
		"departments": len(departments),
		"employees": len(employees),
		"customers": len(customers),
		"suppliers": len(suppliers),
		"items": len(items),
	}
