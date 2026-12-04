/* global frappe, __ */

frappe.ui.form.on("POS Opening Entry", {
	refresh(frm) {
		const doc = frm.doc;
		if (doc.docstatus !== 1 || doc.status !== "Open" || doc.pos_closing_entry) return;
		if (!frm.has_perm("write") || !frm.has_perm("submit")) return;
		if (doc.user !== frappe.session.user && !frm.has_perm("amend")) return;

		frm.add_custom_button(__("Cambiar fecha de inicio"), () => {
			if (frm.is_dirty()) {
				frappe.msgprint(__("Guarde los cambios de la apertura antes de cambiar su fecha de inicio."));
				return;
			}
			const previous = doc.period_start_date;
			const dialog = new frappe.ui.Dialog({
				title: __("Cambiar fecha de inicio"),
				fields: [{
					fieldname: "start",
					fieldtype: "Datetime",
					label: __("Nueva fecha y hora de inicio"),
					// The Datetime control accepts seconds. Keep the original precision for the stale-edit check.
					default: previous.replace(/\.\d+$/, ""),
					reqd: 1,
					description: __("El cierre incluirá las facturas del turno a partir de esta fecha y hora."),
				}],
				primary_action_label: __("Guardar"),
				async primary_action({ start }) {
					dialog.disable_primary_action();
					try {
						await frappe.call({
							method: "retail_tools.utils.pos_opening.change_start",
							args: { opening_name: doc.name, new_start: start, previous_start: previous },
							freeze: true,
						});
						dialog.hide();
						await frm.reload_doc();
						frappe.show_alert({ message: __("Fecha de inicio guardada."), indicator: "green" });
					} finally {
						dialog.enable_primary_action();
					}
				},
			});
			dialog.show();
		});
	},
});
