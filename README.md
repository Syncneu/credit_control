# Credit Control — Frappe / ERPNext v15 App

Custom Frappe application built for **J P Polymers Pvt Ltd** to enforce customer credit tiers, approval workflows, contact validation, credit exposure reporting, payment performance analytics, and a whitelisted credit position API.

---

## 1. Installation & Seed Data

1. Get the app into your bench:
   `bench get-app https://github.com/<your-username>/credit_control.git`
2. Install onto your ERPNext v15 site (automatically imports Role, Custom Fields, and Workflow fixtures):
   `bench --site <your-site> install-app credit_control && bench --site <your-site> migrate`
3. Populate dummy company, 3 credit tiers, 5 customers, invoices, and payment entries:
   `bench --site <your-site> execute credit_control.setup.seed.create_demo_data`
4. Run unit tests:
   `bench --site <your-site> set-config allow_tests true && bench --site <your-site> run-tests --app credit_control`

---

## 2. Architecture & Design Decisions

- **Zero Core Modifications:** All validations, credit checks, and client scripts attach via `hooks.py` (`doc_events` and `doctype_js`), ensuring full compatibility with future ERPNext upgrades.
- **Single Source of Truth (`credit_control/utils/credit.py`):** Credit exposure (`limit`, `outstanding`, `open_orders`, `headroom`) and payment performance metrics are computed in shared helper functions used consistently across the Sales Order hook, Script Report, and whitelisted API.
- **Ledger-Accurate Outstanding:** Outstanding receivables are aggregated directly from `outstanding_amount` on submitted `Sales Invoice` records (`docstatus = 1`), natively reflecting partial payments and applied credit notes in ERPNext.
- **Configurable Thresholds (`Credit Control Settings`):** Rating thresholds (`Good`, `Watch`, `Poor`) are stored in a Single DocType so finance managers can adjust rules without code changes.
- **Packaged as Code:** Custom Fields, the `Credit Approver` role, Workflow states, and transitions are exported as JSON fixtures and automatically imported on `bench install-app`.

---

## 3. API Endpoint Documentation

- **Endpoint:** `POST /api/method/credit_control.api.get_credit_position`
- **Permissions:** Restricted server-side via `frappe.only_for(("Sales User", "Sales Manager", "Credit Approver"))`.
- **Payload:** `{"customer": "Apex Moldings Ltd"}`
- **Response Fields:** `customer`, `credit_tier`, `limit`, `outstanding`, `open_orders`, `headroom`, `lifetime_rating`, `last_6_orders_rating`.

---


**Example JSON Response:**
```json
{
  "message": {
    "customer": "Apex Moldings Ltd",
    "credit_tier": "Tier C - Standard",
    "credit_limit": 100000.0,
    "outstanding": 45000.0,
    "open_orders": 20000.0,
    "available_headroom": 35000.0,
    "lifetime_rating": "Watch",
    "last_6_orders_rating": "Good"
  }
}
```

---

## 4. Assumptions & Edge Cases Handled

| Edge Case | How Handled / Planned Approach |
| :--- | :--- |
| **Customer with no Credit Tier** | Treated as unrestricted (`credit_limit` check skipped on Sales Order submit; reported with blank tier and `0.0` headroom). |
| **Fewer than 6 past orders** | Aggregates invoices linked to however many submitted Sales Orders exist (1–5); displays `"No payment history"` if zero invoices exist. |
| **Credit Notes & Partial Payments** | `Sales Invoice.outstanding_amount` automatically deducts partial Payment Entries and linked Credit Notes (`is_return = 1`). Settlement date checks the latest date across `Payment Entry Reference`, `Journal Entry Account`, and return `Sales Invoice` records. |
| **Self-Approval Prevention** | Enforced both in the Workflow transition (`allow_self_approval = 0`) and server-side in `validate` / `before_submit` (`doc.owner == frappe.session.user`). |
| **Amending Cancelled Orders** | Frappe copies `amended_from` onto the new draft; `credit_override_by` and `credit_override_on` are re-stamped upon fresh submission. |
| **Multi-Currency Orders** | Evaluates in company base currency (`grand_total` / `outstanding_amount`). For multi-currency accounts, `base_grand_total` should be compared against company-currency tier limits. |

---

## 5. Known Gaps & Next Steps

- Add automated email/desk notifications when a Sales Order enters `Pending Credit Approval`.
- Add a scheduled daily job to flag customers whose `Available Headroom` turns negative due to overdue interest or manual Journal Entries.
- Expand unit test coverage to include multi-invoice partial payment settlement dates and API role-rejection tests.
