# Copyright (c) 2026, Ernesto Ruiz and contributors
# For license information, please see license.txt

"""Short print links for submitted POS invoices."""

from urllib.parse import quote, urlencode

import frappe
from frappe import _
from frappe.utils import add_days, cint, get_url, getdate, today

from retail_tools.utils.pos_print_format import POS_INVOICE_PRINT_FORMAT_NAME


def _pos_print_format_80mm() -> str:
	if frappe.db.get_value("Print Format", POS_INVOICE_PRINT_FORMAT_NAME, "doc_type") != "POS Invoice":
		frappe.throw(_("El formato de factura POS de 80 mm no está disponible."))
	return POS_INVOICE_PRINT_FORMAT_NAME


def _setting_enabled(fieldname: str, default: bool = False) -> bool:
	if not frappe.get_meta("Retail Tools Settings").has_field(fieldname):
		return default
	value = frappe.db.get_single_value("Retail Tools Settings", fieldname)
	return default if value in (None, "") else bool(cint(value))


def _setting_value(fieldname: str, default: str = "") -> str:
	if not frappe.get_meta("Retail Tools Settings").has_field(fieldname):
		return default
	value = frappe.db.get_single_value("Retail Tools Settings", fieldname)
	return default if value is None else value


@frappe.whitelist()
def get_pos_receipt_options() -> dict[str, bool | str]:
	"""Expose POS display, shipping, and discount options without exposing the password."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Debe iniciar sesión para consultar las opciones del Punto de Venta."), frappe.PermissionError)
	return {
		"hide_email_receipt": _setting_enabled("hide_pos_email_receipt"),
		"enable_whatsapp_link": _setting_enabled("enable_pos_whatsapp_link", default=True),
		"show_shipping_button": _setting_enabled("show_pos_shipping_button", default=True),
		"shipping_item": _setting_value("pos_shipping_item", default="E001"),
		"newest_cart_item_first": _setting_enabled("show_newest_cart_item_first", default=True),
		"show_item_codes": _setting_enabled("show_pos_item_codes"),
		"allow_discount_without_profile_permission": _setting_enabled(
			"allow_pos_discount_without_profile_permission"
		),
		"require_discount_password": _setting_enabled("require_pos_discount_password"),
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

	_pos_print_format_80mm()
	expiry_days = max(1, cint(frappe.get_system_settings("document_share_key_expiry")) or 90)
	expires_on = add_days(today(), expiry_days)
	key = invoice.get_document_share_key(expires_on=expires_on)
	base_url = get_url(allow_header_override=False).rstrip("/")
	encoded_key = quote(key, safe="")
	invoice_url = f"{base_url}/r/{encoded_key}"
	phone = frappe.db.get_value("Customer", invoice.customer, "mobile_no") if invoice.customer else None

	return {
		"invoice_name": invoice.name,
		"invoice_url": invoice_url,
		"phone": phone or "",
	}


def resolve_pos_receipt_url(key: str | None) -> str | None:
	"""Resolve a short receipt link through Frappe's existing share key."""
	if not isinstance(key, str) or not key or len(key) > 128:
		return None

	share = frappe.db.get_value(
		"Document Share Key",
		{"reference_doctype": "POS Invoice", "key": key},
		["reference_docname", "expires_on"],
		as_dict=True,
	)
	if not share or (share["expires_on"] and getdate(share["expires_on"]) < getdate(today())):
		return None
	if frappe.db.get_value("POS Invoice", share["reference_docname"], "docstatus") != 1:
		return None
	if frappe.db.get_value("Print Format", POS_INVOICE_PRINT_FORMAT_NAME, "doc_type") != "POS Invoice":
		return None

	return "/printview?" + urlencode(
		{
			"doctype": "POS Invoice",
			"name": share["reference_docname"],
			"format": POS_INVOICE_PRINT_FORMAT_NAME,
			"key": key,
			"no_letterhead": 1,
		}
	)
