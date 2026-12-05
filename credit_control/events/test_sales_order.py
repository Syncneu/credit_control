import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

class TestCreditControl(FrappeTestCase):
    def setUp(self):
        from credit_control.setup.seed import setup_metadata
        setup_metadata()
        leaf_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "Commercial"
        leaf_territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "India"

        if not frappe.db.exists("Credit Tier", "Test Tier 50k"):
            frappe.get_doc({
                "doctype": "Credit Tier",
                "tier_name": "Test Tier 50k",
                "credit_limit": 50000,
                "payment_terms": 30
            }).insert(ignore_permissions=True)

        if not frappe.db.exists("Customer", "_Test Credit Customer"):
            frappe.get_doc({
                "doctype": "Customer",
                "customer_name": "_Test Credit Customer",
                "customer_group": leaf_group,
                "territory": leaf_territory,
                "credit_tier": "Test Tier 50k"
            }).insert(ignore_permissions=True)

        self.contact = frappe.get_doc({
            "doctype": "Contact",
            "first_name": "TestBuyer",
            "links": [{"link_doctype": "Customer", "link_name": "_Test Credit Customer"}]
        }).insert(ignore_permissions=True).name

        if not frappe.db.exists("Item", "_Test Polymer Item"):
            frappe.get_doc({
                "doctype": "Item",
                "item_code": "_Test Polymer Item",
                "item_group": "All Item Groups",
                "stock_uom": "Kg",
                "is_stock_item": 0
            }).insert(ignore_permissions=True)

    def _make_so(self, amount, contact=None):
        company = frappe.db.get_value("Company", {}, "name")
        return frappe.get_doc({
            "doctype": "Sales Order",
            "customer": "_Test Credit Customer",
            "company": company,
            "delivery_date": add_days(nowdate(), 7),
            "contact_person": contact,
            "items": [{"item_code": "_Test Polymer Item", "qty": 1, "rate": amount}]
        })

    def test_contact_required(self):
        so = self._make_so(10000, contact=None)
        self.assertRaises(frappe.ValidationError, so.insert)

    def test_within_limit_submits(self):
        so = self._make_so(25000, contact=self.contact)
        so.insert()
        so.submit()
        self.assertEqual(so.docstatus, 1)

    def test_over_limit_blocked_for_regular_user(self):
        so = self._make_so(75000, contact=self.contact)
        so.insert()
        self.assertRaises(frappe.ValidationError, so.submit)

    def test_over_limit_override_by_approver(self):
        frappe.get_doc("User", frappe.session.user).add_roles("Credit Approver")
        so = self._make_so(75000, contact=self.contact)
        so.credit_override_reason = "Approved against LC"
        so.insert()
        so.submit()
        self.assertEqual(so.docstatus, 1)
        self.assertEqual(so.credit_override_by, frappe.session.user)
