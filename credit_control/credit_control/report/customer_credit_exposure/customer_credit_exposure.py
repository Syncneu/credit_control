import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate, date_diff
from credit_control.utils.credit import get_customer_credit_position, get_payment_performance_data

def execute(filters=None):
    filters = filters or {}
    columns = [
        {"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 180},
        {"fieldname": "credit_tier", "label": _("Credit Tier"), "fieldtype": "Link", "options": "Credit Tier", "width": 120},
        {"fieldname": "credit_limit", "label": _("Credit Limit"), "fieldtype": "Currency", "width": 130},
        {"fieldname": "outstanding", "label": _("Outstanding"), "fieldtype": "Currency", "width": 130},
        {"fieldname": "open_orders", "label": _("Open Sales Orders"), "fieldtype": "Currency", "width": 140},
        {"fieldname": "headroom", "label": _("Available Headroom"), "fieldtype": "Currency", "width": 140},
        {"fieldname": "oldest_overdue", "label": _("Oldest Overdue (Days)"), "fieldtype": "Int", "width": 140},
        {"fieldname": "lifetime_rating", "label": _("Payment Rating"), "fieldtype": "Data", "width": 130},
        {"fieldname": "is_over_limit", "label": _("Over Limit"), "fieldtype": "Check", "hidden": 1},
    ]

    cust_filters = {"disabled": 0}
    if filters.get("territory"):
        cust_filters["territory"] = filters["territory"]
    if filters.get("credit_tier"):
        cust_filters["credit_tier"] = filters["credit_tier"]

    customers = frappe.get_all("Customer", filters=cust_filters, fields=["name", "credit_tier"])
    company = filters.get("company")
    today = getdate(nowdate())
    data = []

    for c in customers:
        pos = get_customer_credit_position(c.name, company)
        perf = get_payment_performance_data(c.name, company)

        inv_f = {"customer": c.name, "docstatus": 1, "outstanding_amount": [">", 0], "due_date": ["<", today]}
        if company:
            inv_f["company"] = company
        oldest_due = frappe.db.get_value("Sales Invoice", inv_f, "min(due_date)")
        oldest_overdue = date_diff(today, getdate(oldest_due)) if oldest_due else 0
        over_limit = 1 if (pos["credit_tier"] and pos["headroom"] < 0) else 0

        data.append({
            "customer": c.name,
            "credit_tier": pos["credit_tier"],
            "credit_limit": pos["limit"],
            "outstanding": pos["outstanding"],
            "open_orders": pos["open_orders"],
            "headroom": pos["headroom"],
            "oldest_overdue": oldest_overdue,
            "lifetime_rating": perf["lifetime"]["rating"],
            "is_over_limit": over_limit,
        })

    return columns, data
