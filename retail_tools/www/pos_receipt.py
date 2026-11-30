"""Redirect public short links to Frappe's POS invoice print view."""

import frappe

from retail_tools.utils.pos_invoice_share import resolve_pos_receipt_url


no_cache = 1


def get_context(context):
	url = resolve_pos_receipt_url(frappe.form_dict.get("key"))
	if not url:
		raise frappe.PageDoesNotExistError
	frappe.local.flags.redirect_location = url
	raise frappe.Redirect(302)
