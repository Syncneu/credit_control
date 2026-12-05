frappe.query_reports["Customer Credit Exposure"] = {
    filters: [
        { fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
        { fieldname: "territory", label: __("Territory"), fieldtype: "Link", options: "Territory" },
        { fieldname: "credit_tier", label: __("Credit Tier"), fieldtype: "Link", options: "Credit Tier" }
    ],
    formatter(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        if (data && data.is_over_limit) {
            value = `<span style="color:#dc3545;font-weight:600;">${value}</span>`;
        }
        return value;
    }
};
