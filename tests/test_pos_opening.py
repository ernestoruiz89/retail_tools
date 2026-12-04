"""Corrections to a submitted POS opening and the closing that consumes its start."""

import importlib.util
import sys
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch


class OpeningStartTest(unittest.TestCase):
	def setUp(self):
		self.old = "2026-12-03 14:34:36.896000"
		self.earlier = "2026-12-03 08:00:00"
		self.later = "2026-12-03 15:00:00"
		self.opening = Mock(docstatus=1, status="Open", user="cashier", pos_profile="POS",
			company="Store", period_start_date=self.old, pos_closing_entry=None)
		self.opening.name = "OPEN-1"
		self.frappe = Mock()
		self.frappe._ = lambda text: text
		self.frappe.whitelist = lambda **kwargs: lambda fn: fn
		self.frappe.session.user = "cashier"
		self.frappe.throw.side_effect = ValueError
		self.comment = Mock()
		self.frappe.get_doc.side_effect = lambda arg, *args, **kwargs: self.comment if isinstance(arg, dict) else self.opening
		self.frappe.db.exists.return_value = False
		utils = SimpleNamespace(format_datetime=str, get_datetime=datetime.fromisoformat,
			now_datetime=lambda: datetime(2026, 12, 3, 18))
		path = Path(__file__).resolve().parents[1] / "retail_tools/utils/pos_opening.py"
		spec = importlib.util.spec_from_file_location("opening_under_test", path)
		self.api = importlib.util.module_from_spec(spec)
		with patch.dict(sys.modules, {"frappe": self.frappe, "frappe.utils": utils,
			"frappe.query_builder.functions": SimpleNamespace(Coalesce=Mock(), CombineDatetime=Mock())}):
			spec.loader.exec_module(self.api)

	def change(self, new):
		self.api.change_start(self.opening.name, new, self.old)

	def test_earlier_start_updates_only_the_start_and_records_the_change(self):
		self.change(self.earlier)
		self.assertEqual(self.frappe.get_doc.call_args_list[0], call("POS Opening Entry", "OPEN-1", for_update=True))
		self.assertEqual(self.opening.check_permission.call_args_list, [call("write"), call("submit")])
		self.opening.db_set.assert_called_once_with("period_start_date", datetime.fromisoformat(self.earlier))
		self.assertIn(self.earlier, self.frappe.get_doc.call_args.args[0]["content"])
		self.comment.insert.assert_called_once_with(ignore_permissions=True)

	def test_other_cashiers_opening_requires_amend_permission(self):
		self.frappe.session.user = "other"
		def check(permission):
			if permission == "amend":
				raise PermissionError
		self.opening.check_permission.side_effect = check
		with self.assertRaises(PermissionError):
			self.change(self.earlier)
		self.opening.db_set.assert_not_called()

	def test_invalid_future_or_stale_input(self):
		for value in ("", "not a date", "2026-12-04 00:00:00"):
			with self.subTest(value=value), self.assertRaises(ValueError):
				self.change(value)
		self.opening.period_start_date = self.later
		with self.assertRaises(ValueError):
			self.change(self.earlier)
		self.opening.db_set.assert_not_called()

	def test_closed_linked_closing_and_overlapping_shift(self):
		self.opening.status = "Closed"
		with self.assertRaises(ValueError):
			self.change(self.earlier)
		self.opening.status = "Open"
		for lookup in ([True], [False, True]):
			self.frappe.db.exists.side_effect = lookup
			with self.assertRaises(ValueError):
				self.change(self.earlier)
		self.opening.db_set.assert_not_called()

	def test_later_start_checks_unclosed_invoices_of_both_types(self):
		for invoices in ([[("POS-1",)]], [[], [("SALE-1",)]]):
			with patch.object(self.api, "_excluded_invoice", side_effect=invoices), self.assertRaises(ValueError):
				self.change(self.later)
		self.opening.db_set.assert_not_called()
		with patch.object(self.api, "_excluded_invoice", return_value=[]) as lookup:
			self.change(self.later)
			self.assertEqual([c.args[0] for c in lookup.call_args_list], ["POS Invoice", "Sales Invoice"])
		self.opening.db_set.assert_called_once()

	def test_ui_seconds_and_stale_closing(self):
		start_to_seconds = self.old.split(".")[0]
		self.change(start_to_seconds)
		self.opening.db_set.assert_not_called()
		closing = SimpleNamespace(pos_opening_entry="OPEN-1", period_start_date=start_to_seconds)
		self.frappe.db.get_value.return_value = self.old
		self.api.validate_closing_start(closing)
		self.frappe.db.get_value.side_effect = [self.earlier, None, self.earlier, "audit-entry"]
		self.api.validate_closing_start(closing)
		with self.assertRaises(ValueError):
			self.api.validate_closing_start(closing)
