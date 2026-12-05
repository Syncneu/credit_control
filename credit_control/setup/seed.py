import frappe
from frappe.utils import add_days, nowdate

def setup_metadata():
    if not frappe.db.exists("Role", "Credit Approver"):
        frappe.get_doc({"doctype": "Role", "role_name": "Credit Approver", "desk_access": 1}).insert(ignore_permissions=True)

    custom_fields = [
        {"dt": "Customer", "fieldname": "credit_tier", "label": "Credit Tier", "fieldtype": "Link", "options": "Credit Tier", "insert_after": "customer_group", "module": "Credit Control"},
        {"dt": "Sales Order", "fieldname": "credit_override_section", "label": "Credit Override", "fieldtype": "Section Break", "insert_after": "terms", "module": "Credit Control"},
        {"dt": "Sales Order", "fieldname": "credit_override_by", "label": "Credit Override By", "fieldtype": "Link", "options": "User", "read_only": 1, "insert_after": "credit_override_section", "module": "Credit Control"},
        {"dt": "Sales Order", "fieldname": "credit_override_on", "label": "Credit Override On", "fieldtype": "Datetime", "read_only": 1, "insert_after": "credit_override_by", "module": "Credit Control"},
        {"dt": "Sales Order", "fieldname": "credit_override_reason", "label": "Credit Override Reason", "fieldtype": "Small Text", "read_only": 1, "insert_after": "credit_override_on", "module": "Credit Control"},
    ]
    for cf in custom_fields:
        name = f"{cf['dt']}-{cf['fieldname']}"
        if not frappe.db.exists("Custom Field", name):
            frappe.get_doc({"doctype": "Custom Field", **cf}).insert(ignore_permissions=True)

    for state, style in [("Draft", "Primary"), ("Pending Credit Approval", "Warning"), ("Approved", "Success"), ("Rejected", "Danger")]:
        if not frappe.db.exists("Workflow State", state):
            frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(ignore_permissions=True)

    for action in ["Submit for Credit Approval", "Approve", "Reject"]:
        if not frappe.db.exists("Workflow Action Master", action):
            frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(ignore_permissions=True)

    if not frappe.db.exists("Workflow", "Sales Order Credit Approval"):
        wf = frappe.get_doc({
            "doctype": "Workflow",
            "workflow_name": "Sales Order Credit Approval",
            "document_type": "Sales Order",
            "is_active": 1,
            "send_email_alert": 0,
            "workflow_state_field": "workflow_state",
            "states": [
                {"state": "Draft", "doc_status": "0", "allow_edit": "Sales User"},
                {"state": "Pending Credit Approval", "doc_status": "0", "allow_edit": "Credit Approver"},
                {"state": "Approved", "doc_status": "1", "allow_edit": "Credit Approver"},
                {"state": "Rejected", "doc_status": "0", "allow_edit": "Credit Approver"},
            ],
            "transitions": [
                {"state": "Draft", "action": "Submit for Credit Approval", "next_state": "Pending Credit Approval", "allowed": "Sales User", "allow_self_approval": 1},
                {"state": "Draft", "action": "Approve", "next_state": "Approved", "allowed": "Sales User", "allow_self_approval": 1},
                {"state": "Pending Credit Approval", "action": "Approve", "next_state": "Approved", "allowed": "Credit Approver", "allow_self_approval": 0},
                {"state": "Pending Credit Approval", "action": "Reject", "next_state": "Rejected", "allowed": "Credit Approver", "allow_self_approval": 0},
            ]
        })
        wf.insert(ignore_permissions=True)
    frappe.db.commit()

def create_demo_data():
    setup_metadata()
    company = frappe.db.get_value("Company", {}, "name") or "J P Polymers Pvt Ltd"
    leaf_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "Commercial"
    leaf_territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "India"

    tiers = [
        {"tier_name": "Tier C - Standard", "credit_limit": 100000, "payment_terms": 15},
        {"tier_name": "Tier B - Silver", "credit_limit": 500000, "payment_terms": 30},
        {"tier_name": "Tier A - Gold", "credit_limit": 1500000, "payment_terms": 45},
    ]
    for t in tiers:
        if not frappe.db.exists("Credit Tier", t["tier_name"]):
            frappe.get_doc({"doctype": "Credit Tier", **t}).insert(ignore_permissions=True)

    item_code = "POLY-HDPE-001"
    if not frappe.db.exists("Item", item_code):
        frappe.get_doc({
            "doctype": "Item",
            "item_code": item_code,
            "item_name": "HDPE Granules Injection Grade",
            "item_group": "All Item Groups",
            "stock_uom": "Kg",
            "is_stock_item": 0,
            "standard_rate": 120
        }).insert(ignore_permissions=True)

    customers = [
        ("Apex Moldings Ltd", "Tier C - Standard"),
        ("Bharat Plastotech Pvt Ltd", "Tier C - Standard"),
        ("Chakan Auto Polymers", "Tier B - Silver"),
        ("Deccan Packaging Solutions", "Tier B - Silver"),
        ("Everest Industrial Extrusions", "Tier A - Gold"),
    ]
    for cname, tier in customers:
        if not frappe.db.exists("Customer", cname):
            frappe.get_doc({
                "doctype": "Customer",
                "customer_name": cname,
                "customer_type": "Company",
                "customer_group": leaf_group,
                "territory": leaf_territory,
                "credit_tier": tier
            }).insert(ignore_permissions=True)

        if not frappe.db.exists("Contact", {"first_name": cname.split()[0]}):
            frappe.get_doc({
                "doctype": "Contact",
                "first_name": cname.split()[0],
                "last_name": "Purchase",
                "email_ids": [{"email_id": f"accounts@{cname.split()[0].lower()}.example.com", "is_primary": 1}],
                "links": [{"link_doctype": "Customer", "link_name": cname}]
            }).insert(ignore_permissions=True)

    income_acc = frappe.db.get_value("Company", company, "default_income_account")
    receivable_acc = frappe.db.get_value("Company", company, "default_receivable_account")

    if not frappe.db.exists("Sales Invoice", {"customer": "Apex Moldings Ltd", "docstatus": 1}):
        si = frappe.get_doc({
            "doctype": "Sales Invoice",
            "customer": "Apex Moldings Ltd",
            "company": company,
            "set_posting_time": 1,
            "posting_date": add_days(nowdate(), -40),
            "due_date": add_days(nowdate(), -25),
            "debit_to": receivable_acc,
            "items": [{"item_code": item_code, "qty": 1000, "rate": 120, "income_account": income_acc}]
        })
        si.insert(ignore_permissions=True)
        si.submit()

    if not frappe.db.exists("Sales Invoice", {"customer": "Everest Industrial Extrusions", "docstatus": 1}):
        si2 = frappe.get_doc({
            "doctype": "Sales Invoice",
            "customer": "Everest Industrial Extrusions",
            "company": company,
            "set_posting_time": 1,
            "posting_date": add_days(nowdate(), -30),
            "due_date": add_days(nowdate(), 15),
            "debit_to": receivable_acc,
            "items": [{"item_code": item_code, "qty": 2000, "rate": 120, "income_account": income_acc}]
        })
        si2.insert(ignore_permissions=True)
        si2.submit()

        from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
        pe = get_payment_entry("Sales Invoice", si2.name)
        pe.posting_date = add_days(nowdate(), -10)
        pe.reference_no = "NEFT-001"
        pe.reference_date = pe.posting_date
        pe.insert(ignore_permissions=True)
        pe.submit()

    frappe.db.commit()
    print("Demo data created successfully!")
