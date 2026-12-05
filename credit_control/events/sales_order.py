import frappe
from frappe import _
from frappe.utils import flt, now_datetime
from credit_control.utils.credit import get_customer_credit_position

def validate_sales_order(doc, method=None):
    # Part 4: Contact enforcement
    if not doc.contact_person:
        frappe.throw(_("Contact Person is mandatory. Please select or create a Contact before saving."))

    # Part 3: Prevent self-approval
    if doc.get("workflow_state") == "Approved" and doc.owner == frappe.session.user:
        frappe.throw(_("You cannot approve a Sales Order that you created."))

def before_submit_sales_order(doc, method=None):
    # Part 3: Prevent self-approval on submit
    if doc.get("workflow_state") == "Approved" and doc.owner == frappe.session.user:
        frappe.throw(_("You cannot approve a Sales Order that you created."))

    pos = get_customer_credit_position(doc.customer, doc.company)
    if not pos["credit_tier"]:
        return

    credit_limit = flt(pos["limit"])
    outstanding = flt(pos["outstanding"])
    total_exposure = outstanding + flt(doc.grand_total)

    if total_exposure > credit_limit:
        shortfall = total_exposure - credit_limit
        roles = frappe.get_roles(frappe.session.user)
        if "Credit Approver" not in roles:
            frappe.throw(
                _("Credit Limit Exceeded for {0}.<br>"
                  "<b>Credit Limit:</b> {1}<br>"
                  "<b>Current Outstanding:</b> {2}<br>"
                  "<b>This Order:</b> {3}<br>"
                  "<b>Shortfall:</b> {4}<br>"
                  "Submit for Credit Approval or contact a Credit Approver.").format(
                    doc.customer,
                    frappe.format_value(credit_limit, {"fieldtype": "Currency"}),
                    frappe.format_value(outstanding, {"fieldtype": "Currency"}),
                    frappe.format_value(doc.grand_total, {"fieldtype": "Currency"}),
                    frappe.format_value(shortfall, {"fieldtype": "Currency"}),
                ),
                title=_("Credit Limit Exceeded")
            )
        else:
            if not doc.get("credit_override_reason"):
                frappe.throw(_("Credit Approver override requires an Override Reason before submitting an over-limit Sales Order."))
            doc.credit_override_by = frappe.session.user
            doc.credit_override_on = now_datetime()
