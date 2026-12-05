frappe.ui.form.on("Sales Order", {
    refresh(frm) {
        // Part 4: Quick Contact Creation Button
        if (frm.doc.docstatus === 0) {
            frm.add_custom_button(__("New Contact"), () => {
                if (!frm.doc.customer) {
                    frappe.msgprint(__("Please select a Customer first."));
                    return;
                }
                const d = new frappe.ui.Dialog({
                    title: __("Create Contact for {0}", [frm.doc.customer]),
                    fields: [
                        { fieldname: "first_name", fieldtype: "Data", label: __("First Name"), reqd: 1 },
                        { fieldname: "last_name", fieldtype: "Data", label: __("Last Name") },
                        { fieldname: "email_id", fieldtype: "Data", label: __("Email"), options: "Email" },
                        { fieldname: "mobile_no", fieldtype: "Data", label: __("Mobile No") }
                    ],
                    primary_action_label: __("Create & Link"),
                    primary_action(values) {
                        frappe.call({
                            method: "credit_control.api.create_customer_contact",
                            args: {
                                customer: frm.doc.customer,
                                first_name: values.first_name,
                                last_name: values.last_name || "",
                                email_id: values.email_id || "",
                                mobile_no: values.mobile_no || ""
                            },
                            callback(r) {
                                if (r.message) {
                                    frm.set_value("contact_person", r.message);
                                    d.hide();
                                    frappe.show_alert({ message: __("Contact {0} created and linked", [r.message]), indicator: "green" });
                                }
                            }
                        });
                    }
                });
                d.show();
            });
        }

        // Part 2: Override Reason button for Credit Approver
        if (frm.doc.docstatus === 0 && frappe.user.has_role("Credit Approver")) {
            frm.add_custom_button(__("Set Credit Override Reason"), () => {
                frappe.prompt(
                    [{ fieldname: "reason", fieldtype: "Small Text", label: __("Override Reason"), reqd: 1, default: frm.doc.credit_override_reason }],
                    (vals) => {
                        frm.set_value("credit_override_reason", vals.reason);
                        frm.save();
                    },
                    __("Credit Override Justification")
                );
            }, __("Credit Control"));
        }

        // Part 7: Payment Performance Panel for Credit Approver when Pending Credit Approval
        if (frm.doc.workflow_state === "Pending Credit Approval" && frappe.user.has_role("Credit Approver") && frm.doc.customer) {
            frappe.call({
                method: "credit_control.api.get_payment_performance",
                args: { customer: frm.doc.customer, company: frm.doc.company, exclude_so: frm.doc.name },
                callback(r) {
                    if (!r.message) return;
                    const badge = (rating) => {
                        const colors = { "Good": "#28a745", "Watch": "#e0a800", "Poor": "#dc3545", "No payment history": "#6c757d" };
                        const bg = colors[rating] || "#6c757d";
                        return `<span style="background:${bg};color:#fff;padding:2px 8px;border-radius:10px;font-weight:600;font-size:12px;">${rating}</span>`;
                    };
                    const renderCard = (title, m) => {
                        if (!m.has_history) {
                            return `<div style="flex:1;border:1px solid #d1d8dd;border-radius:6px;padding:12px;background:#f9fafb;">
                                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                                    <strong>${title}</strong> ${badge(m.rating)}
                                </div>
                                <div style="color:#6c757d;font-style:italic;">No payment history</div>
                            </div>`;
                        }
                        return `<div style="flex:1;border:1px solid #d1d8dd;border-radius:6px;padding:12px;background:#fff;">
                            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                                <strong>${title} (${m.total_invoices} inv)</strong> ${badge(m.rating)}
                            </div>
                            <table style="width:100%;font-size:12px;">
                                <tr><td>Avg Days to Pay:</td><td style="text-align:right;"><b>${m.avg_days_to_pay} d</b></td></tr>
                                <tr><td>Avg Days Late:</td><td style="text-align:right;"><b>${m.avg_days_late} d</b></td></tr>
                                <tr><td>Paid On Time:</td><td style="text-align:right;"><b>${m.pct_on_time}%</b></td></tr>
                                <tr><td>Longest Delay:</td><td style="text-align:right;"><b>${m.longest_delay} d</b></td></tr>
                                <tr><td>Currently Overdue:</td><td style="text-align:right;"><b>${m.overdue_count} (${format_currency(m.overdue_value, frm.doc.currency)})</b></td></tr>
                            </table>
                        </div>`;
                    };
                    const html = `<div style="display:flex;gap:12px;margin:8px 0;">
                        ${renderCard("Lifetime", r.message.lifetime)}
                        ${renderCard("Last 6 Orders", r.message.last_6_orders)}
                    </div>`;
                    frm.dashboard.add_section(html, __("Customer Payment Performance"));
                    frm.dashboard.show();
                }
            });
        }
    }
});
