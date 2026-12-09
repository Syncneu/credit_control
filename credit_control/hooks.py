app_name = "credit_control"
app_title = "Credit Control"
app_publisher = "Darshan Veerapur"
app_description = "Custom Credit Control app for ERPNext v15"
app_email = "syncneu@gmail.com"
app_license = "mit"

app_include_css = "/assets/credit_control/css/credit_control.css"

doctype_js = {
    "Sales Order": "public/js/sales_order.js",
    "Customer": "public/js/customer.js",
}

doc_events = {
    "Sales Order": {
        "validate": "credit_control.events.sales_order.validate_sales_order",
        "before_submit": "credit_control.events.sales_order.before_submit_sales_order",
    }
}

fixtures = [
    {"dt": "Role", "filters": [["name", "=", "Credit Approver"]]},
    {"dt": "Custom Field", "filters": [["module", "=", "Credit Control"]]},
    {"dt": "Workflow", "filters": [["document_type", "=", "Sales Order"]]},
    {"dt": "Workflow State"},
    {"dt": "Workflow Action Master"},
    {"dt": "Number Card", "filters": [["module", "=", "Credit Control"]]},
    {"dt": "Workspace", "filters": [["name", "=", "Credit Control"]]},
]
