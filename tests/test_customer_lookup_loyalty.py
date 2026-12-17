"""Check the customer lookup against ERPNext loyalty ledger entries."""

import importlib
import sqlite3
import sys
import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch


class CustomerLookupLoyaltyTest(unittest.TestCase):
	def setUp(self):
		self.db = sqlite3.connect(":memory:")
		self.addCleanup(self.db.close)
		self.db.row_factory = sqlite3.Row
		self.db.execute("""
			CREATE TABLE `tabLoyalty Point Entry` (
				customer TEXT, loyalty_program TEXT, docstatus INTEGER,
				posting_date TEXT, expiry_date TEXT, loyalty_points INTEGER
			)
		""")
		frappe = SimpleNamespace(
			_=str,
			whitelist=lambda: lambda fn: fn,
			db=SimpleNamespace(exists=lambda *args: True, get_value=lambda *args: "Club", sql=self.sql),
		)
		utils = SimpleNamespace(
			nowdate=lambda: "2026-12-16",
			add_days=lambda day, days: (date.fromisoformat(day) + timedelta(days=days)).isoformat(),
		)
		with patch.dict(sys.modules, {"frappe": frappe, "frappe.utils": utils}):
			self.lookup = importlib.import_module("retail_tools.retail_tools.page.customer_lookup.customer_lookup")

	def sql(self, query, params, as_dict):
		return [SimpleNamespace(**dict(row)) for row in self.db.execute(query.replace("%s", "?"), params)]

	def test_pos_points_are_available_without_submission(self):
		self.db.execute("""
			INSERT INTO `tabLoyalty Point Entry` VALUES ('A', 'Club', 0, '2026-12-16', '2027-12-16', 63)
		""")
		self.assertEqual(self.lookup._get_loyalty_points("A"),
			{"program": "Club", "total_points": 63, "expiring_soon": 0})
		self.assertEqual(self.lookup._get_loyalty_points("B")["total_points"], 0)

	def test_available_and_expiring_balances_net_redemptions_within_program(self):
		self.db.executemany("INSERT INTO `tabLoyalty Point Entry` VALUES (?, ?, ?, ?, ?, ?)", [
			("A", "Club", 0, "2026-12-01", "2027-01-15", 40),
			("A", "Club", 0, "2026-12-16", "2027-01-15", -15),
			("A", "Club", 0, "2026-12-01", "2026-12-16", 5),
			("A", "Club", 0, "2026-12-16", "9999-12-31", 10),
			("A", "Club", 0, "2026-12-01", "2026-12-15", 100),
			("A", "Club", 0, "2026-12-17", "2027-01-10", 100),
			("A", "Club", 2, "2026-12-01", "2027-01-10", 100),
			("B", "Club", 0, "2026-12-01", "2027-01-10", 100),
			("A", "Other", 0, "2026-12-01", "2027-01-10", 100),
		])
		self.assertEqual(self.lookup._get_loyalty_points("A"),
			{"program": "Club", "total_points": 40, "expiring_soon": 30})
