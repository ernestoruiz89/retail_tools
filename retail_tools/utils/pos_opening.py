"""Correct the start of an open POS shift before reconciliation."""

from datetime import datetime

import frappe
from frappe import _
from frappe.query_builder.functions import Coalesce, CombineDatetime
from frappe.utils import get_datetime, now_datetime


START_CHANGE_SUBJECT = "POS Opening Entry.period_start_date"


def _parse_start(value):
	try:
		start = datetime.fromisoformat(value)
	except (TypeError, ValueError):
		frappe.throw(_("Ingrese una fecha y hora de inicio válidas."))
	if start.tzinfo is not None:
		frappe.throw(_("La fecha de inicio debe estar en la zona horaria del sitio."))
	return start


def _excluded_invoice(doctype, opening, old, new):
	invoice = frappe.qb.DocType(doctype)
	posted = CombineDatetime(invoice.posting_date, invoice.posting_time)
	query = frappe.qb.from_(invoice).select(invoice.name).where(
		(invoice.docstatus == 1)
		& (invoice.owner == opening.user)
		& (invoice.pos_profile == opening.pos_profile)
		& (posted >= old)
		& (posted < new)
	)
	if doctype == "Sales Invoice":
		query = query.where(
			(invoice.is_created_using_pos == 1)
			& (invoice.is_pos == 1)
			& (Coalesce(invoice.pos_closing_entry, "") == "")
		)
	else:
		query = query.where(Coalesce(invoice.consolidated_invoice, "") == "")
	return query.limit(1).run()


@frappe.whitelist(methods=["POST"])
def change_start(opening_name: str, new_start: str, previous_start: str):
	opening = frappe.get_doc("POS Opening Entry", opening_name, for_update=True)
	opening.check_permission("write")
	opening.check_permission("submit")
	if opening.user != frappe.session.user:
		opening.check_permission("amend")
	if opening.docstatus != 1 or opening.status != "Open" or opening.pos_closing_entry:
		frappe.throw(_("Solo se puede cambiar la fecha de una apertura POS enviada y abierta."))

	old = get_datetime(opening.period_start_date)
	new = _parse_start(new_start)
	if old != _parse_start(previous_start):
		frappe.throw(_("La fecha de inicio cambió. Recargue la apertura e inténtelo de nuevo."))
	# The form displays seconds, while ERPNext creates openings with microseconds.
	if new == old or new == old.replace(microsecond=0):
		return
	if new > now_datetime():
		frappe.throw(_("La fecha de inicio no puede ser futura."))
	if frappe.db.exists("POS Closing Entry", {"pos_opening_entry": opening.name, "docstatus": ["<", 2]}):
		frappe.throw(_("Ya existe un cierre vinculado a esta apertura. Revíselo antes de cambiar el inicio."))

	if new < old:
		if frappe.db.exists("POS Closing Entry", {
			"docstatus": 1, "company": opening.company, "pos_profile": opening.pos_profile,
			"user": opening.user, "period_end_date": [">=", new], "period_start_date": ["<=", old],
		}):
			frappe.throw(_("El nuevo inicio se superpone con un turno ya cerrado de este cajero y perfil POS."))
	else:
		excluded = _excluded_invoice("POS Invoice", opening, old, new)
		# Newer ERPNext versions also close Sales Invoices created directly in the POS.
		sales_meta = frappe.get_meta("Sales Invoice")
		if not excluded and sales_meta.has_field("pos_closing_entry") and sales_meta.has_field("is_created_using_pos"):
			excluded = _excluded_invoice("Sales Invoice", opening, old, new)
		if excluded:
			frappe.throw(_("La nueva fecha dejaría fuera del cierre la factura {0}.").format(excluded[0][0]))

	opening.db_set("period_start_date", new)
	frappe.get_doc({
		"doctype": "Comment",
		"comment_type": "Info",
		"comment_email": frappe.session.user,
		"reference_doctype": "POS Opening Entry",
		"reference_name": opening.name,
		"subject": START_CHANGE_SUBJECT,
		"content": _("Fecha de inicio POS cambiada de {0} a {1}.").format(old, new),
	}).insert(ignore_permissions=True)


def validate_closing_start(doc, method=None):
	"""Serialize a closing with a correction and reject a stale fetched start."""
	if not doc.pos_opening_entry or not doc.period_start_date:
		return
	current = frappe.db.get_value("POS Opening Entry", doc.pos_opening_entry, "period_start_date", for_update=True)
	if not current:
		return
	start = get_datetime(current)
	if get_datetime(doc.period_start_date) in (start, start.replace(microsecond=0)):
		return
	# Keep existing closings on their usual validation path unless this opening was corrected.
	if frappe.db.get_value(
		"Comment",
		{
			"reference_doctype": "POS Opening Entry",
			"reference_name": doc.pos_opening_entry,
			"comment_type": "Info",
			"subject": START_CHANGE_SUBJECT,
		},
		"name",
		for_update=True,
	):
		frappe.throw(_("La fecha de apertura cambió. Vuelva a seleccionar la apertura POS para recalcular el cierre."))
