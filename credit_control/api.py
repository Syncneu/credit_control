import frappe
from frappe import _
from credit_control.utils.credit import get_customer_credit_position, get_payment_performance_data

@frappe.whitelist()
def get_credit_position(customer, company=None):
    frappe.only_for(("Sales User", "Sales Manager", "Credit Approver"))
    if not frappe.db.exists("Customer", customer):
        frappe.throw(_("Customer {0} does not exist").format(customer), frappe.DoesNotExistError)

    pos = get_customer_credit_position(customer, company)
    perf = get_payment_performance_data(customer, company)
    return {
        "customer": customer,
        "credit_tier": pos["credit_tier"],
        "limit": pos["limit"],
        "outstanding": pos["outstanding"],
        "open_orders": pos["open_orders"],
        "headroom": pos["headroom"],
        "lifetime_rating": perf["lifetime"]["rating"],
        "last_6_orders_rating": perf["last_6_orders"]["rating"],
    }

@frappe.whitelist()
def get_payment_performance(customer, company=None, exclude_so=None):
    frappe.only_for(("Credit Approver", "System Manager"))
    return get_payment_performance_data(customer, company, exclude_so)

@frappe.whitelist()
def create_customer_contact(customer, first_name, last_name="", email_id="", mobile_no=""):
    if not customer or not first_name:
        frappe.throw(_("Customer and First Name are required."))
    contact = frappe.get_doc({
        "doctype": "Contact",
        "first_name": first_name,
        "last_name": last_name,
        "links": [{"link_doctype": "Customer", "link_name": customer}]
    })
    if email_id:
        contact.append("email_ids", {"email_id": email_id, "is_primary": 1})
    if mobile_no:
        contact.append("phone_nos", {"phone": mobile_no, "is_primary_mobile_no": 1})
    contact.insert(ignore_permissions=True)
    return contact.name
