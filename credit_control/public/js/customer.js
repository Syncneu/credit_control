frappe.ui.form.on("Customer", {
  refresh(frm) {
    if (frm.is_new()) return;
    frappe.call({
      method: "credit_control.api.get_credit_position",
      args: { customer: frm.doc.name },
      callback(r) {
        if (!r.message) return;
        const d = r.message;
        const fmt = (v) => format_currency(v || 0);
        const badgeClass = (rating) => {
          if (rating === "Good") return "cc-badge-good";
          if (rating === "Watch") return "cc-badge-watch";
          if (rating === "Poor") return "cc-badge-poor";
          return "cc-badge-neutral";
        };
        const headroomColor = d.available_headroom < 0 ? "#dc2626" : "#16a34a";
        const html = `
          <div class="cc-card-grid">
            <div class="cc-card">
              <div class="cc-card-label">Credit Tier & Limit</div>
              <div class="cc-card-value">${frappe.utils.escape_html(d.credit_tier || "Unassigned")}</div>
              <div style="font-size:12px;color:var(--text-muted);margin-top:2px;">Limit: ${fmt(d.credit_limit)}</div>
            </div>
            <div class="cc-card">
              <div class="cc-card-label">Outstanding & Open Orders</div>
              <div class="cc-card-value">${fmt((d.outstanding || 0) + (d.open_orders || 0))}</div>
              <div style="font-size:12px;color:var(--text-muted);margin-top:2px;">Billed: ${fmt(d.outstanding)} · Open SO: ${fmt(d.open_orders)}</div>
            </div>
            <div class="cc-card">
              <div class="cc-card-label">Available Headroom</div>
              <div class="cc-card-value" style="color:${headroomColor}">${fmt(d.available_headroom)}</div>
              <div style="font-size:12px;margin-top:4px;">Lifetime: <span class="cc-badge ${badgeClass(d.lifetime_rating)}">${d.lifetime_rating}</span></div>
            </div>
          </div>`;
        frm.dashboard.add_section(html, __("Credit Control Position"));
        frm.dashboard.show();
      }
    });
  }
});
