# Copyright (c) 2026, Ernesto Ruiz and contributors
# For license information, please see license.txt

"""Expiring print links for submitted POS invoices."""

from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.utils import add_days, cint, get_url, today

from retail_tools.utils.pos_print_format import POS_INVOICE_PRINT_FORMAT_NAME


def _pos_print_format_80mm() -> str:
	if frappe.db.get_value("Print Format", POS_INVOICE_PRINT_FORMAT_NAME, "doc_type") != "POS Invoice":
		frappe.throw(_("El formato de factura POS de 80 mm no está disponible."))
	return POS_INVOICE_PRINT_FORMAT_NAME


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
	"""Issue a Frappe Document Share Key for the public receipt URL."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Debe iniciar sesión para compartir una factura POS."), frappe.PermissionError)
	if not _setting_enabled("enable_pos_whatsapp_link", default=True):
		frappe.throw(_("El envío de enlaces por WhatsApp está desactivado en Retail Tools Settings."))

	invoice = frappe.get_doc("POS Invoice", invoice_name)
	invoice.check_permission("print")
	if invoice.docstatus != 1:
		frappe.throw(_("Solo se pueden compartir facturas POS enviadas."))

	print_format = _pos_print_format_80mm()
	expiry_days = max(1, cint(frappe.get_system_settings("document_share_key_expiry")) or 90)
	expires_on = add_days(today(), expiry_days)
	key = invoice.get_document_share_key(expires_on=expires_on)
	base_url = get_url(allow_header_override=False).rstrip("/")
	common = {
		"doctype": "POS Invoice",
		"name": invoice.name,
		"format": print_format,
		"key": key,
		"no_letterhead": 1,
	}
	invoice_url = f"{base_url}/printview?{urlencode(common)}"
	phone = frappe.db.get_value("Customer", invoice.customer, "mobile_no") if invoice.customer else None

	return {
		"invoice_name": invoice.name,
		"invoice_url": invoice_url,
		"phone": phone or "",
	}
