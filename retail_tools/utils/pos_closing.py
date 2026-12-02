"""Amounts paid with loyalty points on the invoices included in a POS closing."""

import frappe
from frappe.utils import flt


def get_pos_closing_loyalty_amount(closing_entry):
	"""Sum the stored redemption amount without changing cash reconciliation."""
	invoice_names = {"POS Invoice": set(), "Sales Invoice": set()}
	for table_field in ("pos_invoices", "sales_invoices", "pos_transactions"):
		for row in closing_entry.get(table_field) or []:
			for doctype, link_field in (("POS Invoice", "pos_invoice"), ("Sales Invoice", "sales_invoice")):
				if name := row.get(link_field):
					invoice_names[doctype].add(name)

	total = 0.0
	for doctype, names in invoice_names.items():
		if not names:
			continue
		invoices = frappe.get_all(
			doctype,
			filters={
				"name": ["in", sorted(names)],
				"docstatus": 1,
				"redeem_loyalty_points": 1,
			},
			fields=["loyalty_amount"],
			limit_page_length=0,
		)
		total += sum(flt(invoice.loyalty_amount) for invoice in invoices)
	return total
