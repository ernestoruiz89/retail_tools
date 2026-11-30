# Copyright (c) 2026, Ernesto Ruiz and contributors
# For license information, please see license.txt

"""Expiring print and PDF links for submitted POS invoices."""

from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.utils import add_days, cint, get_url, today


def _pos_print_format(invoice) -> str:
	profile_format = (
		frappe.db.get_value("POS Profile", invoice.pos_profile, "print_format") if invoice.pos_profile else None
	)
	if profile_format and frappe.db.get_value("Print Format", profile_format, "doc_type") == "POS Invoice":
		return profile_format
	return "Standard"


def _setting_enabled(fieldname: str, default: bool = False) -> bool:
	value = frappe.db.get_single_value("Retail Tools Settings", fieldname)
	return default if value in (None, "") else bool(cint(value))


@frappe.whitelist()
def get_pos_receipt_options() -> dict[str, bool]:
	"""Expose only the POS button options to signed-in cashiers."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Debe iniciar sesión para consultar las opciones del Punto de Venta."), frappe.PermissionError)
	return {
		"hide_email_receipt": _setting_enabled("hide_pos_email_receipt"),
		"enable_whatsapp_link": _setting_enabled("enable_pos_whatsapp_link", default=True),
	}


@frappe.whitelist()
def get_pos_invoice_share(invoice_name: str) -> dict[str, str]:
	"""Issue one Frappe Document Share Key for both public receipt URLs."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Debe iniciar sesión para compartir una factura POS."), frappe.PermissionError)
	if not _setting_enabled("enable_pos_whatsapp_link", default=True):
		frappe.throw(_("El envío de enlaces por WhatsApp está desactivado en Retail Tools Settings."))

	invoice = frappe.get_doc("POS Invoice", invoice_name)
	invoice.check_permission("print")
	if invoice.docstatus != 1:
		frappe.throw(_("Solo se pueden compartir facturas POS enviadas."))

	expiry_days = max(1, cint(frappe.get_system_settings("document_share_key_expiry")) or 90)
	expires_on = add_days(today(), expiry_days)
	key = invoice.get_document_share_key(expires_on=expires_on)
	print_format = _pos_print_format(invoice)
	base_url = get_url(allow_header_override=False).rstrip("/")
	common = {"doctype": "POS Invoice", "name": invoice.name, "format": print_format, "key": key}
	invoice_url = f"{base_url}/printview?{urlencode(common)}"
	pdf_url = f"{base_url}/api/method/frappe.utils.print_format.download_pdf?{urlencode(common)}"
	phone = frappe.db.get_value("Customer", invoice.customer, "mobile_no") if invoice.customer else None

	return {
		"invoice_name": invoice.name,
		"invoice_url": invoice_url,
		"pdf_url": pdf_url,
		"phone": phone or "",
		"expires_on": str(expires_on),
	}
