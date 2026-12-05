import frappe
from frappe.utils import flt, getdate, nowdate, date_diff

def get_customer_credit_position(customer, company=None):
    tier_name = frappe.db.get_value("Customer", customer, "credit_tier")
    credit_limit = flt(frappe.db.get_value("Credit Tier", tier_name, "credit_limit")) if tier_name else 0.0

    inv_filters = {"customer": customer, "docstatus": 1}
    if company:
        inv_filters["company"] = company

    outstanding = flt(frappe.db.get_value("Sales Invoice", inv_filters, "sum(outstanding_amount)"))

    so_conditions = ["customer = %(customer)s", "docstatus = 1", "status NOT IN ('Closed', 'Completed', 'Cancelled')"]
    params = {"customer": customer}
    if company:
        so_conditions.append("company = %(company)s")
        params["company"] = company

    open_orders = flt(frappe.db.sql(f"""
        SELECT COALESCE(SUM(grand_total * (1 - COALESCE(per_billed, 0) / 100.0)), 0)
        FROM `tabSales Order`
        WHERE {" AND ".join(so_conditions)}
    """, params)[0][0])

    headroom = credit_limit - (outstanding + open_orders) if tier_name else 0.0
    return {
        "customer": customer,
        "credit_tier": tier_name or "",
        "limit": credit_limit,
        "outstanding": outstanding,
        "open_orders": open_orders,
        "headroom": headroom,
    }

def _compute_metrics_for_invoices(invoices):
    if not invoices:
        return {
            "has_history": False,
            "total_invoices": 0,
            "avg_days_to_pay": 0,
            "avg_days_late": 0,
            "pct_on_time": 0,
            "longest_delay": 0,
            "overdue_count": 0,
            "overdue_value": 0.0,
            "rating": "No payment history",
        }

    today = getdate(nowdate())
    days_to_pay_list = []
    days_late_list = []
    on_time_count = 0
    longest_delay = 0
    overdue_count = 0
    overdue_value = 0.0

    inv_names = [inv.name for inv in invoices]
    pe_dates = dict(frappe.db.sql("""
        SELECT per.reference_name, MAX(pe.posting_date)
        FROM `tabPayment Entry Reference` per
        JOIN `tabPayment Entry` pe ON pe.name = per.parent
        WHERE pe.docstatus = 1 AND per.reference_doctype = 'Sales Invoice'
          AND per.reference_name IN %(names)s
        GROUP BY per.reference_name
    """, {"names": inv_names}))

    je_dates = dict(frappe.db.sql("""
        SELECT jea.reference_name, MAX(je.posting_date)
        FROM `tabJournal Entry Account` jea
        JOIN `tabJournal Entry` je ON je.name = jea.parent
        WHERE je.docstatus = 1 AND jea.reference_type = 'Sales Invoice'
          AND jea.reference_name IN %(names)s
        GROUP BY jea.reference_name
    """, {"names": inv_names}))

    cn_dates = dict(frappe.db.sql("""
        SELECT return_against, MAX(posting_date)
        FROM `tabSales Invoice`
        WHERE docstatus = 1 AND is_return = 1 AND return_against IN %(names)s
        GROUP BY return_against
    """, {"names": inv_names}))

    for inv in invoices:
        posting_date = getdate(inv.posting_date)
        due_date = getdate(inv.due_date or inv.posting_date)
        outstanding = flt(inv.outstanding_amount)

        if outstanding <= 0:
            candidates = [d for d in (pe_dates.get(inv.name), je_dates.get(inv.name), cn_dates.get(inv.name), inv.modified.date()) if d]
            settled_date = getdate(max(candidates))
            dtp = max(0, date_diff(settled_date, posting_date))
            delay = max(0, date_diff(settled_date, due_date))
            days_to_pay_list.append(dtp)
            days_late_list.append(delay)
            if settled_date <= due_date:
                on_time_count += 1
            if delay > longest_delay:
                longest_delay = delay
        else:
            if today > due_date:
                delay = date_diff(today, due_date)
                days_late_list.append(delay)
                overdue_count += 1
                overdue_value += outstanding
                if delay > longest_delay:
                    longest_delay = delay
            else:
                days_late_list.append(0)
                on_time_count += 1

    total = len(invoices)
    avg_dtp = round(sum(days_to_pay_list) / len(days_to_pay_list), 1) if days_to_pay_list else 0.0
    avg_late = round(sum(days_late_list) / total, 1) if total else 0.0
    pct_on_time = round((on_time_count / total) * 100.0, 1) if total else 0.0

    settings = frappe.get_cached_doc("Credit Control Settings")
    good_pct = flt(settings.good_min_on_time_pct or 90)
    good_delay = int(settings.good_max_delay_days or 7)
    watch_pct = flt(settings.watch_min_on_time_pct or 70)
    watch_delay = int(settings.watch_max_delay_days or 15)

    if pct_on_time >= good_pct and avg_late <= good_delay:
        rating = "Good"
    elif pct_on_time >= watch_pct and avg_late <= watch_delay:
        rating = "Watch"
    else:
        rating = "Poor"

    return {
        "has_history": True,
        "total_invoices": total,
        "avg_days_to_pay": avg_dtp,
        "avg_days_late": avg_late,
        "pct_on_time": pct_on_time,
        "longest_delay": longest_delay,
        "overdue_count": overdue_count,
        "overdue_value": flt(overdue_value, 2),
        "rating": rating,
    }

def get_payment_performance_data(customer, company=None, exclude_so=None):
    filters = {"customer": customer, "docstatus": 1, "is_return": 0}
    if company:
        filters["company"] = company

    lifetime_invoices = frappe.get_all(
        "Sales Invoice",
        filters=filters,
        fields=["name", "posting_date", "due_date", "grand_total", "outstanding_amount", "modified"]
    )
    lifetime = _compute_metrics_for_invoices(lifetime_invoices)

    so_filters = {"customer": customer, "docstatus": 1}
    if company:
        so_filters["company"] = company
    if exclude_so:
        so_filters["name"] = ["!=", exclude_so]

    recent_sos = frappe.get_all(
        "Sales Order",
        filters=so_filters,
        fields=["name"],
        order_by="transaction_date desc, creation desc",
        limit=6
    )
    last_6_invoices = []
    if recent_sos:
        so_names = [s.name for s in recent_sos]
        inv_names = frappe.get_all(
            "Sales Invoice Item",
            filters={"sales_order": ["in", so_names], "docstatus": 1},
            pluck="parent",
            distinct=True
        )
        if inv_names:
            inv_f = {"name": ["in", inv_names], "docstatus": 1, "is_return": 0}
            if company:
                inv_f["company"] = company
            last_6_invoices = frappe.get_all(
                "Sales Invoice",
                filters=inv_f,
                fields=["name", "posting_date", "due_date", "grand_total", "outstanding_amount", "modified"]
            )

    last_6 = _compute_metrics_for_invoices(last_6_invoices)
    return {"lifetime": lifetime, "last_6_orders": last_6}
