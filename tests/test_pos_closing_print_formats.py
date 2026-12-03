"""Render thermal POS closing formats and verify their installation."""

import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

from jinja2 import Environment, FileSystemLoader

from retail_tools.utils.pos_closing_print_format import (
	POS_CLOSING_50MM_BOLD_PRINT_FORMAT_NAME,
	POS_CLOSING_50MM_PRINT_FORMAT_CSS,
	POS_CLOSING_50MM_PRINT_FORMAT_HTML,
	POS_CLOSING_50MM_PRINT_FORMAT_NAME,
	POS_CLOSING_50MM_PRINT_FORMATS,
	POS_CLOSING_80MM_BOLD_PRINT_FORMAT_HTML,
	POS_CLOSING_80MM_BOLD_PRINT_FORMAT_NAME,
	POS_CLOSING_PRINT_FORMATS,
)


APP_ROOT = Path(__file__).resolve().parents[1]


class PosClosingPrintFormatsTest(unittest.TestCase):
	def test_formats_render_sales_payments_and_points(self):
		translations = {
			"POS CLOSING": "CIERRE DE CAJA",
			"Paid with Points": "Pagado con puntos",
			"Opening": "Apertura",
			"Expected": "Esperado",
			"Closing": "Cierre",
			"Difference": "Diferencia",
		}
		closing = {
			"company": "Punto Accesorios", "name": "POS-CLO-1", "pos_profile": "POS",
			"user": "cashier@example.com", "period_start_date": "2026-12-01 09:00",
			"period_end_date": "2026-12-01 18:00", "total_quantity": 3,
			"net_total": 360, "grand_total": 360,
			"pos_invoices": [{
				"pos_invoice": "ACC-PSINV-2026-00014", "customer": "Cliente Generico",
				"posting_date": "2026-12-01", "grand_total": 360, "is_return": 0,
			}],
			"payment_reconciliation": [{
				"mode_of_payment": "Efectivo", "opening_amount": 2000,
				"expected_amount": 335, "closing_amount": 335, "difference": 0,
			}],
		}
		fake_frappe = types.SimpleNamespace(
			format=lambda value, options: f"C$ {float(value or 0):,.2f}"
			if options["fieldtype"] == "Currency" else str(value),
			utils=types.SimpleNamespace(now=lambda: "2026-12-01 18:00"),
		)
		env = Environment(loader=FileSystemLoader(APP_ROOT))
		for name, html, css, font_size in POS_CLOSING_PRINT_FORMATS:
			with self.subTest(name=name):
				rendered = env.from_string(html).render(
					doc=closing, frappe=fake_frappe, _=lambda text: translations.get(text, text),
					get_pos_closing_loyalty_amount=lambda doc: 25,
				)
				self.assertIn("CIERRE DE CAJA", rendered)
				self.assertIn("Pagado con puntos", rendered)
				self.assertIn("C$ 25.00", rendered)
				self.assertIn("ACC-PSINV-2026-00014", rendered)
				self.assertIn("Efectivo", rendered)
				self.assertIn("Apertura", rendered)
				self.assertIn("Esperado", rendered)
				self.assertIn("Diferencia", rendered)
				if name == POS_CLOSING_80MM_BOLD_PRINT_FORMAT_NAME:
					self.assertIn("width: 80mm !important;", css)
					self.assertIn("font-weight: 700;", css)
					self.assertEqual(font_size, 12)
				else:
					self.assertIn("size: 50mm auto;", css)
					self.assertEqual(font_size, 11 if name == POS_CLOSING_50MM_BOLD_PRINT_FORMAT_NAME else 9)

		self.assertEqual(POS_CLOSING_50MM_PRINT_FORMAT_NAME, "Cierre POS 50mm")
		self.assertEqual(POS_CLOSING_50MM_BOLD_PRINT_FORMAT_NAME, "Cierre POS 50mm Negrita")
		self.assertIn("font-family: 'Courier New'", POS_CLOSING_50MM_PRINT_FORMAT_CSS)
		self.assertIn("font-weight: 700;", POS_CLOSING_50MM_PRINT_FORMATS[1][2])
		self.assertIn("font-family: Arial", POS_CLOSING_50MM_PRINT_FORMATS[1][2])

		closing["pos_transactions"] = [{
			"pos_invoice": "LEGACY-1", "customer": "Cliente Generico",
			"posting_date": "2026-12-01", "grand_total": 360, "is_return": 0,
		}]
		rendered = env.from_string(POS_CLOSING_50MM_PRINT_FORMAT_HTML).render(
			doc=closing, frappe=fake_frappe, _=lambda text: translations.get(text, text),
			get_pos_closing_loyalty_amount=lambda doc: 25,
		)
		self.assertIn("LEGACY-1", rendered)
		self.assertNotIn("ACC-PSINV-2026-00014", rendered)

		closing["pos_transactions"] = []
		closing["sales_invoices"] = [{
			"sales_invoice": "RETURN-1", "customer": "Cliente", "posting_date": "2026-12-01",
			"grand_total": -20, "is_return": 1,
		}]
		rendered = env.from_string(POS_CLOSING_80MM_BOLD_PRINT_FORMAT_HTML).render(
			doc=closing, frappe=fake_frappe, _=lambda text: translations.get(text, text),
			get_pos_closing_loyalty_amount=lambda doc: 0,
		)
		self.assertRegex(rendered, r'ACC-PSINV-2026-00014 <small[^>]*>\(2026-12-01\)</small></span>')
		self.assertRegex(rendered, r'RETURN-1 <small[^>]*>\(2026-12-01\)</small></span>')
		self.assertIn('<div class="pcr50-customer">RET · Cliente</div>', rendered)
		self.assertIn("C$ -20.00", rendered)

	def test_new_formats_are_editable_and_not_overwritten_on_migrate(self):
		inserted = []
		existing = set()

		class FakeDoc:
			def __init__(self, payload):
				self.payload = payload

			def insert(self, ignore_permissions=False):
				inserted.append(self.payload)
				existing.add(self.payload["name"])

		fake_frappe = types.ModuleType("frappe")
		fake_frappe.db = types.SimpleNamespace(
			exists=lambda doctype, name: doctype == "DocType" and name == "POS Closing Entry"
			or doctype == "Print Format" and name in existing,
		)
		fake_frappe.get_doc = lambda payload: FakeDoc(payload)
		fake_utils = types.ModuleType("frappe.utils")
		fake_utils.cint = int
		fake_custom_field = types.ModuleType("frappe.custom.doctype.custom_field.custom_field")
		fake_custom_field.create_custom_fields = lambda *args, **kwargs: None
		with mock.patch.dict(sys.modules, {
			"frappe": fake_frappe,
			"frappe.utils": fake_utils,
			"frappe.custom": types.ModuleType("frappe.custom"),
			"frappe.custom.doctype": types.ModuleType("frappe.custom.doctype"),
			"frappe.custom.doctype.custom_field": types.ModuleType("frappe.custom.doctype.custom_field"),
			"frappe.custom.doctype.custom_field.custom_field": fake_custom_field,
		}):
			sys.modules.pop("retail_tools.setup", None)
			setup = importlib.import_module("retail_tools.setup")
			setup.setup_pos_closing_print_formats()
			setup.setup_pos_closing_print_formats()
			sys.modules.pop("retail_tools.setup", None)

		self.assertEqual(len(inserted), 3)
		self.assertEqual({entry["name"] for entry in inserted}, {
			POS_CLOSING_50MM_PRINT_FORMAT_NAME,
			POS_CLOSING_50MM_BOLD_PRINT_FORMAT_NAME,
			POS_CLOSING_80MM_BOLD_PRINT_FORMAT_NAME,
		})
		for entry in inserted:
			self.assertEqual(entry["doc_type"], "POS Closing Entry")
			self.assertEqual(entry["standard"], "No")
			self.assertEqual(entry["custom_format"], 1)
			self.assertNotIn("default_print_language", entry)
			self.assertEqual(entry["page_number"], "Hide")
			self.assertEqual(entry["margin_left"], 0)


if __name__ == "__main__":
	unittest.main()
