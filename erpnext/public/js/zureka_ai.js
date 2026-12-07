(() => {
	const isAdmin = () => frappe.session && frappe.session.user === "Administrator";

	const QUICK_PROMPTS = [
		{
			label: "Full Company & Departmental Audit",
			prompt:
				"Perform a comprehensive executive audit across all departments, finance, sales, purchasing, inventory, HR, manufacturing, projects, and support. Highlight top KPIs, bottlenecks, overdue invoices, low stock, and concrete action items.",
		},
		{
			label: "Department Performance",
			prompt:
				"Analyze the selected department in detail: headcount, active projects/tasks, operational output, risks, and recommendations.",
		},
		{
			label: "Finance & Cashflow",
			prompt:
				"Analyze Sales Invoices, Purchase Invoices, outstanding receivables, payment entries, and cashflow risks.",
		},
		{
			label: "Inventory & Procurement",
			prompt:
				"Analyze stock levels, warehouse valuation, reorder risks, and open Purchase Orders.",
		},
		{
			label: "HR & Workforce",
			prompt:
				"Analyze Employees, Departments, Leave Applications, Attendance, Salary Slips, and Expense Claims across HR.",
		},
		{
			label: "Helpdesk & Support",
			prompt:
				"Analyze HD Tickets, Issues, SLAs, open support priorities, and customer bottlenecks.",
		},
		{
			label: "Sales & CRM Pipeline",
			prompt:
				"Analyze Leads, Opportunities, Quotations, Sales Orders, and top customers with conversion recommendations.",
		},
	];

	function openZurekaAIDialog() {
		if (!isAdmin()) {
			frappe.msgprint(__("Only Administrator can access Zureka Gemma 4 AI."));
			return;
		}

		frappe.call({
			method: "erpnext.utilities.gemini_ai.get_dashboard_overview",
			callback: (r) => {
				const overview = r.message || {};
				const departments = overview.departments || ["All Departments"];
				const doctypes = ["", ...(overview.doctypes || [])];

				const dialog = new frappe.ui.Dialog({
					title: __("Zureka Gemma 4 AI — Executive & Departmental Analysis"),
					size: "extra-large",
					fields: [
						{
							fieldtype: "HTML",
							fieldname: "quick_prompts_html",
						},
						{
							fieldtype: "Select",
							fieldname: "department",
							label: __("Department Scope"),
							options: departments,
							default: "All Departments",
						},
						{
							fieldtype: "Column Break",
						},
						{
							fieldtype: "Select",
							fieldname: "doctype",
							label: __("Focus DocType (Optional)"),
							options: doctypes,
							default: "",
						},
						{
							fieldtype: "Section Break",
						},
						{
							fieldtype: "Small Text",
							fieldname: "prompt",
							label: __("Prompt / Question for Gemma 4 AI"),
							reqd: 1,
							default: QUICK_PROMPTS[0].prompt,
						},
						{
							fieldtype: "HTML",
							fieldname: "result_html",
						},
					],
					primary_action_label: __("Run AI Analysis"),
					primary_action: (values) => {
						const resultWrap = dialog.fields_dict.result_html.$wrapper;
						resultWrap.html(
							`<div style="padding:16px;border:1px solid rgba(201,162,63,0.45);border-radius:8px;background:#faf6ea;color:#111c30;">
								<strong>Analyzing live system &amp; departmental data with Gemma 4 (${frappe.utils.escape_html(overview.model || "gemma-4-31b-it")})...</strong>
							</div>`
						);
						frappe.call({
							method: "erpnext.utilities.gemini_ai.analyze",
							args: {
								prompt: values.prompt,
								department: values.department || "All Departments",
								doctype: values.doctype || null,
							},
							callback: (res) => {
								const text = res.message?.analysis || "";
								const rendered = frappe.markdown ? frappe.markdown(text) : frappe.utils.escape_html(text).replace(/\n/g, "<br>");
								resultWrap.html(
									`<div style="padding:18px;border:1px solid #c9a23f;border-left:4px solid #c9a23f;border-radius:8px;background:#ffffff;color:#111c30;max-height:420px;overflow-y:auto;">
										<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;border-bottom:1px solid rgba(17,28,48,0.12);padding-bottom:8px;">
											<span style="font-weight:700;color:#111c30;">Zureka AI Report — ${frappe.utils.escape_html(values.department || "All Departments")}</span>
											<span style="font-size:12px;color:#4a5a75;">Model: ${frappe.utils.escape_html(res.message?.model || "")}</span>
										</div>
										<div class="zureka-ai-markdown">${rendered}</div>
									</div>`
								);
							},
							error: () => {
								resultWrap.html(
									`<div style="padding:12px;border-radius:8px;background:#fff1f2;color:#9f1239;border:1px solid #fda4af;">
										Failed to run Gemma 4 AI analysis. Check server logs or GEMINI_API_KEY.
									</div>`
								);
							},
						});
					},
				});

				const quickWrap = dialog.fields_dict.quick_prompts_html.$wrapper;
				const buttonsHtml = QUICK_PROMPTS.map(
					(q, idx) =>
						`<button type="button" class="btn btn-xs btn-default zureka-ai-quick" data-idx="${idx}" style="margin:0 6px 6px 0;border:1px solid #c9a23f;">${frappe.utils.escape_html(q.label)}</button>`
				).join("");
				quickWrap.html(`<div style="margin-bottom:8px;"><div style="font-size:12px;font-weight:600;margin-bottom:6px;color:#4a5a75;">Quick Departmental Prompts:</div>${buttonsHtml}</div>`);
				quickWrap.find(".zureka-ai-quick").on("click", function () {
					const item = QUICK_PROMPTS[Number($(this).attr("data-idx"))];
					if (item) {
						dialog.set_value("prompt", item.prompt);
					}
				});

				dialog.show();
			},
		});
	}

	function injectAdminButton() {
		if (!isAdmin()) return;

		if (!document.getElementById("zureka-ai-nav-btn")) {
			const navRight = document.querySelector(
				"header.navbar .navbar-nav:last-child, header.navbar .navbar-collapse .navbar-nav, .navbar .navbar-nav:last-child"
			);
			if (navRight) {
				const li = document.createElement("li");
				li.className = "nav-item";
				li.innerHTML = `<button id="zureka-ai-nav-btn" type="button" class="btn btn-xs" style="margin:6px 8px;background:#c9a23f;color:#111c30;font-weight:700;border-radius:6px;padding:5px 12px;border:1px solid #111c30;cursor:pointer;">Ask AI</button>`;
				li.querySelector("button").addEventListener("click", openZurekaAIDialog);
				navRight.prepend(li);
			}
		}

		// User profile dropdown link for Administrator
		const userMenu = document.querySelector("#toolbar-user, .dropdown-navbar-user .dropdown-menu");
		if (userMenu && !document.getElementById("zureka-ai-user-link")) {
			const link = document.createElement("a");
			link.id = "zureka-ai-user-link";
			link.className = "dropdown-item";
			link.href = "#";
			link.style.cssText = "font-weight:700;color:#111c30;background:rgba(201,162,63,0.16);";
			link.textContent = __("Ask AI (Gemma 4)");
			link.addEventListener("click", (e) => {
				e.preventDefault();
				openZurekaAIDialog();
			});
			userMenu.prepend(link);
		}

		// Persistent floating Gemma 4 AI button visible only to Administrator
		if (!document.getElementById("zureka-ai-fab")) {
			const fab = document.createElement("button");
			fab.id = "zureka-ai-fab";
			fab.type = "button";
			fab.textContent = "Ask AI";
			fab.title = __("Ask AI — Zureka Gemma 4 Analyst (Ctrl+Shift+A)");
			fab.style.cssText = [
				"position:fixed",
				"bottom:20px",
				"right:20px",
				"z-index:1050",
				"background:#111c30",
				"color:#c9a23f",
				"border:2px solid #c9a23f",
				"border-radius:999px",
				"padding:10px 18px",
				"font-weight:700",
				"font-size:13px",
				"box-shadow:0 6px 18px rgba(17,28,48,0.28)",
				"cursor:pointer",
			].join(";");
			fab.addEventListener("click", openZurekaAIDialog);
			document.body.appendChild(fab);
		}
	}

	window.zurekaOpenGemmaAI = openZurekaAIDialog;

	$(document).on("toolbar_setup app_ready page-change", () => {
		if (isAdmin()) {
			injectAdminButton();
		}
	});

	setTimeout(() => {
		if (isAdmin()) {
			injectAdminButton();
		}
	}, 1200);

	if (frappe.ui?.keys) {
		frappe.ui.keys.add_shortcut({
			shortcut: "ctrl+shift+a",
			action: () => {
				if (isAdmin()) openZurekaAIDialog();
			},
			description: __("Open Zureka Gemini AI Analysis (Administrator Only)"),
		});
	}

	window.zurekaOpenAI = openZurekaAIDialog;
})();
