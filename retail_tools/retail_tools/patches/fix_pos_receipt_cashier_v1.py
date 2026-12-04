"""Update the cashier expression in existing WhatsApp receipt formats."""

import frappe

from retail_tools.utils.pos_print_format import POS_INVOICE_PRINT_FORMAT_NAME


def execute():
	if not frappe.db.exists("Print Format", POS_INVOICE_PRINT_FORMAT_NAME):
		return

	receipt = frappe.get_doc("Print Format", POS_INVOICE_PRINT_FORMAT_NAME)
	legacy = "{{ frappe.utils.get_fullname(doc.owner) }}"
	if receipt.doc_type != "POS Invoice" or legacy not in (receipt.html or ""):
		return

	receipt.html = receipt.html.replace(legacy, '{{ frappe.db.get_value("User", doc.owner, "full_name") or doc.owner }}')
	receipt.save(ignore_permissions=True)
