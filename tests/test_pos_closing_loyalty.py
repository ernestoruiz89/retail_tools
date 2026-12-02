"""Check loyalty redemption totals shown on POS Closing Report."""

import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

from jinja2 import Environment


APP = Path(__file__).resolve().parents[1] / "retail_tools"


class PosClosingLoyaltyTest(unittest.TestCase):
	def test_only_submitted_redeemed_invoices_in_the_closing_are_summed(self):
		calls = []
		amounts = {
			"POS Invoice": {"POS-1": 12.5, "POS-2": -1.5, "POS-OLD": 100},
			"Sales Invoice": {"SI-1": 7.25},
		}

		def get_all(doctype, *, filters, fields, limit_page_length):
			calls.append((doctype, filters, fields, limit_page_length))
			return [
				types.SimpleNamespace(loyalty_amount=amounts[doctype][name])
				for name in filters["name"][1]
				if name in amounts[doctype]
			]

		fake_frappe = types.ModuleType("frappe")
		fake_frappe.get_all = get_all
		fake_utils = types.ModuleType("frappe.utils")
		fake_utils.flt = lambda value: float(value or 0)
		fake_frappe.utils = fake_utils
		with mock.patch.dict(sys.modules, {"frappe": fake_frappe, "frappe.utils": fake_utils}):
			sys.modules.pop("retail_tools.utils.pos_closing", None)
			module = importlib.import_module("retail_tools.utils.pos_closing")
			closing = {
				"pos_invoices": [{"pos_invoice": "POS-1"}, {"pos_invoice": "POS-2"}],
				"sales_invoices": [{"sales_invoice": "SI-1"}],
				"pos_transactions": [{"pos_invoice": "POS-1"}],
			}
			self.assertAlmostEqual(module.get_pos_closing_loyalty_amount(closing), 18.25)
			self.assertEqual(len(calls), 2)
			self.assertEqual(calls[0][1]["name"], ["in", ["POS-1", "POS-2"]])
			self.assertEqual(calls[1][1]["name"], ["in", ["SI-1"]])
			for _, filters, fields, limit in calls:
				self.assertEqual(filters["docstatus"], 1)
				self.assertEqual(filters["redeem_loyalty_points"], 1)
				self.assertEqual(fields, ["loyalty_amount"])
				self.assertEqual(limit, 0)

			calls.clear()
			self.assertEqual(module.get_pos_closing_loyalty_amount({}), 0)
			self.assertEqual(calls, [])
			sys.modules.pop("retail_tools.utils.pos_closing", None)

	def test_closing_format_renders_the_amount(self):
		from retail_tools import hooks

		self.assertIn("retail_tools.utils.pos_closing.get_pos_closing_loyalty_amount", hooks.jinja["methods"])
		template = Environment().from_string(
			(APP / "templates/print_formats/pos_closing.html").read_text(encoding="utf-8")
		)
		closing = types.SimpleNamespace(
			company="Punto Accesorios", name="POS-CLO-1", pos_profile="POS",
			user="cashier@example.com", period_start_date="2026-12-01 09:00",
			period_end_date="2026-12-01 18:00", pos_transactions=[],
			total_quantity=1, net_total=100, grand_total=100, payment_reconciliation=[],
		)
		fake_frappe = types.SimpleNamespace(
			db=types.SimpleNamespace(get_value=lambda *args: "C$"),
			format=lambda value, options: f"C$ {value:.2f}" if options["fieldtype"] == "Currency" else str(value),
			utils=types.SimpleNamespace(now=lambda: "2026-12-01 18:00"),
		)
		rendered = template.render(
			doc=closing, frappe=fake_frappe,
			_=lambda text: "Pagado con puntos" if text == "Paid with Points" else text,
			get_pos_closing_loyalty_amount=lambda doc: 18.25,
		)
		self.assertIn("Pagado con puntos", rendered)
		self.assertIn("C$ 18.25", rendered)


if __name__ == "__main__":
	unittest.main()
