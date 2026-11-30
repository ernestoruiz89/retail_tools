"""POS Invoice WhatsApp links use Frappe's expiring print key."""

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse


MODULE_PATH = Path(__file__).resolve().parents[1] / "retail_tools/utils/pos_invoice_share.py"


class FakeInvoice:
	def __init__(self, docstatus=1):
		self.name = "ACC-PSINV-2026-00013"
		self.customer = "Cliente Genérico"
		self.pos_profile = "Caja"
		self.docstatus = docstatus
		self.print_checked = False
		self.key_expiry = None

	def check_permission(self, permission):
		self.print_checked = permission == "print"

	def get_document_share_key(self, expires_on):
		self.key_expiry = expires_on
		return "secret-token"


def load_module(
	invoice,
	*,
	user="cashier@example.com",
	profile_format="Factura POS con QR",
	whatsapp_enabled=None,
	hide_email_receipt=None,
):
	fake_frappe = types.ModuleType("frappe")
	fake_utils = types.ModuleType("frappe.utils")
	fake_frappe.PermissionError = PermissionError
	fake_frappe._ = lambda message: message
	fake_frappe.whitelist = lambda: lambda function: function
	fake_frappe.session = types.SimpleNamespace(user=user)
	fake_frappe.get_doc = mock.Mock(return_value=invoice)
	fake_frappe.get_system_settings = mock.Mock(return_value=30)
	fake_frappe.throw = lambda message, error=ValueError: (_ for _ in ()).throw(error(message))

	def get_value(doctype, name, field):
		values = {
			("POS Profile", "Caja", "print_format"): profile_format,
			("Print Format", "Factura POS con QR", "doc_type"): "POS Invoice",
			("Customer", "Cliente Genérico", "mobile_no"): "+505 8888-8888",
		}
		return values.get((doctype, name, field))

	def get_single_value(doctype, field):
		return {
			"enable_pos_whatsapp_link": whatsapp_enabled,
			"hide_pos_email_receipt": hide_email_receipt,
		}.get(field)

	fake_frappe.db = types.SimpleNamespace(get_value=get_value, get_single_value=get_single_value)
	fake_utils.cint = int
	fake_utils.today = lambda: "2026-11-30"
	fake_utils.add_days = lambda date, days: "2026-12-30" if (date, days) == ("2026-11-30", 30) else None
	fake_utils.get_url = mock.Mock(return_value="https://pos.example.com/")

	with mock.patch.dict(sys.modules, {"frappe": fake_frappe, "frappe.utils": fake_utils}):
		spec = importlib.util.spec_from_file_location("pos_invoice_share_under_test", MODULE_PATH)
		module = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(module)
	return module, fake_frappe, fake_utils


class PosInvoiceShareTest(unittest.TestCase):
	def test_receipt_options_default_to_current_buttons_and_follow_settings(self):
		module, _, _ = load_module(FakeInvoice())
		self.assertEqual(
			module.get_pos_receipt_options(),
			{"hide_email_receipt": False, "enable_whatsapp_link": True},
		)

		module, _, _ = load_module(FakeInvoice(), hide_email_receipt="1", whatsapp_enabled="0")
		self.assertEqual(
			module.get_pos_receipt_options(),
			{"hide_email_receipt": True, "enable_whatsapp_link": False},
		)

	def test_share_links_use_the_same_expiring_key_and_profile_format(self):
		invoice = FakeInvoice()
		module, frappe, utils = load_module(invoice)
		share = module.get_pos_invoice_share(invoice.name)

		self.assertTrue(invoice.print_checked)
		self.assertEqual(invoice.key_expiry, "2026-12-30")
		self.assertEqual(share["expires_on"], "2026-12-30")
		self.assertEqual(share["phone"], "+505 8888-8888")
		self.assertEqual(share["invoice_name"], invoice.name)
		self.assertEqual(urlparse(share["invoice_url"]).path, "/printview")
		self.assertEqual(
			urlparse(share["pdf_url"]).path,
			"/api/method/frappe.utils.print_format.download_pdf",
		)
		for url in (share["invoice_url"], share["pdf_url"]):
			self.assertEqual(urlparse(url).hostname, "pos.example.com")
			self.assertEqual(
				parse_qs(urlparse(url).query),
				{
					"doctype": ["POS Invoice"],
					"name": [invoice.name],
					"format": ["Factura POS con QR"],
					"key": ["secret-token"],
				},
			)
		utils.get_url.assert_called_once_with(allow_header_override=False)
		frappe.get_doc.assert_called_once_with("POS Invoice", invoice.name)

	def test_guest_and_draft_cannot_create_share_links(self):
		invoice = FakeInvoice()
		module, frappe, _ = load_module(invoice, user="Guest")
		with self.assertRaises(PermissionError):
			module.get_pos_invoice_share(invoice.name)
		with self.assertRaises(PermissionError):
			module.get_pos_receipt_options()
		frappe.get_doc.assert_not_called()

		invoice = FakeInvoice(docstatus=0)
		module, _, _ = load_module(invoice)
		with self.assertRaises(ValueError):
			module.get_pos_invoice_share(invoice.name)
		self.assertIsNone(invoice.key_expiry)

	def test_print_permission_is_required_before_issuing_a_key(self):
		invoice = FakeInvoice()
		invoice.check_permission = mock.Mock(side_effect=PermissionError("print denied"))
		module, _, _ = load_module(invoice)
		with self.assertRaises(PermissionError):
			module.get_pos_invoice_share(invoice.name)
		invoice.check_permission.assert_called_once_with("print")
		self.assertIsNone(invoice.key_expiry)

	def test_disabled_whatsapp_option_blocks_link_creation(self):
		invoice = FakeInvoice()
		module, frappe, _ = load_module(invoice, whatsapp_enabled="0")
		with self.assertRaises(ValueError):
			module.get_pos_invoice_share(invoice.name)
		frappe.get_doc.assert_not_called()
		self.assertIsNone(invoice.key_expiry)

	def test_unrelated_print_format_falls_back_to_standard(self):
		invoice = FakeInvoice()
		module, _, _ = load_module(invoice, profile_format="Sales Invoice Format")
		share = module.get_pos_invoice_share(invoice.name)
		self.assertEqual(parse_qs(urlparse(share["invoice_url"]).query)["format"], ["Standard"])


if __name__ == "__main__":
	unittest.main()
