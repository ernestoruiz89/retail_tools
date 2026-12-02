"""POS Invoice WhatsApp links use Frappe's expiring print key."""

import importlib.util
import sys
import types
import unittest
from datetime import date
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse


MODULE_PATH = Path(__file__).resolve().parents[1] / "retail_tools/utils/pos_invoice_share.py"
ROUTE_PATH = Path(__file__).resolve().parents[1] / "retail_tools/www/pos_receipt.py"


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
	profile_format="Factura POS con QR 50mm",
	print_format_available=True,
	whatsapp_enabled=None,
	hide_email_receipt=None,
	allow_discount_without_profile_permission=None,
	require_discount_password=None,
	show_shipping_button=None,
	shipping_item=None,
	newest_cart_item_first=None,
	show_item_codes=None,
	share_expiry="2026-12-30",
	share_exists=True,
	available_fields=None,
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

	def get_value(doctype, name, field, as_dict=False):
		if doctype == "Document Share Key":
			if share_exists and name == {"reference_doctype": "POS Invoice", "key": "secret-token"}:
				return {"reference_docname": invoice.name, "expires_on": share_expiry}
			return None
		if doctype == "POS Invoice":
			return invoice.docstatus if name == invoice.name and field == "docstatus" else None
		values = {
			("POS Profile", "Caja", "print_format"): profile_format,
			("Print Format", "Factura POS con QR", "doc_type"): (
				"POS Invoice" if print_format_available else None
			),
			("Customer", "Cliente Genérico", "mobile_no"): "+505 8888-8888",
		}
		return values.get((doctype, name, field))

	def get_single_value(doctype, field):
		return {
			"enable_pos_whatsapp_link": whatsapp_enabled,
			"hide_pos_email_receipt": hide_email_receipt,
			"show_pos_shipping_button": show_shipping_button,
			"pos_shipping_item": shipping_item,
			"show_newest_cart_item_first": newest_cart_item_first,
			"show_pos_item_codes": show_item_codes,
			"allow_pos_discount_without_profile_permission": allow_discount_without_profile_permission,
			"require_pos_discount_password": require_discount_password,
		}.get(field)

	fake_frappe.db = types.SimpleNamespace(get_value=get_value, get_single_value=get_single_value)
	fake_frappe.get_meta = lambda doctype: types.SimpleNamespace(
		has_field=lambda field: available_fields is None or field in available_fields
	)
	fake_utils.cint = int
	fake_utils.today = lambda: "2026-11-30"
	fake_utils.getdate = lambda value: date.fromisoformat(str(value)[:10])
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
			{
				"hide_email_receipt": False, "enable_whatsapp_link": True,
				"show_shipping_button": True, "shipping_item": "E001",
				"newest_cart_item_first": True,
				"show_item_codes": False,
				"allow_discount_without_profile_permission": False,
				"require_discount_password": False,
			},
		)

		module, _, _ = load_module(FakeInvoice(), available_fields=set())
		self.assertEqual(
			module.get_pos_receipt_options(),
			{
				"hide_email_receipt": False, "enable_whatsapp_link": True,
				"show_shipping_button": True, "shipping_item": "E001",
				"newest_cart_item_first": True,
				"show_item_codes": False,
				"allow_discount_without_profile_permission": False,
				"require_discount_password": False,
			},
		)

		module, _, _ = load_module(
			FakeInvoice(), hide_email_receipt="1", whatsapp_enabled="0",
			show_shipping_button="0", shipping_item="SERVICIO-ENVIO", newest_cart_item_first="0",
			show_item_codes="1",
			allow_discount_without_profile_permission="1", require_discount_password="1",
		)
		self.assertEqual(
			module.get_pos_receipt_options(),
			{
				"hide_email_receipt": True, "enable_whatsapp_link": False,
				"show_shipping_button": False, "shipping_item": "SERVICIO-ENVIO",
				"newest_cart_item_first": False,
				"show_item_codes": True,
				"allow_discount_without_profile_permission": True,
				"require_discount_password": True,
			},
		)
		module, _, _ = load_module(FakeInvoice(), shipping_item="")
		self.assertEqual(module.get_pos_receipt_options()["shipping_item"], "")

	def test_short_link_redirects_to_80mm_format_even_when_profile_selects_50mm(self):
		invoice = FakeInvoice()
		module, frappe, utils = load_module(invoice)
		share = module.get_pos_invoice_share(invoice.name)

		self.assertTrue(invoice.print_checked)
		self.assertEqual(invoice.key_expiry, "2026-12-30")
		self.assertEqual(share["phone"], "+505 8888-8888")
		self.assertEqual(share["invoice_name"], invoice.name)
		self.assertEqual(urlparse(share["invoice_url"]).path, "/r/secret-token")
		self.assertEqual(urlparse(share["invoice_url"]).query, "")
		self.assertEqual(
			set(share),
			{"invoice_name", "invoice_url", "phone"},
		)
		self.assertEqual(urlparse(share["invoice_url"]).hostname, "pos.example.com")
		self.assertEqual(
			parse_qs(urlparse(module.resolve_pos_receipt_url("secret-token")).query),
			{
				"doctype": ["POS Invoice"],
				"name": [invoice.name],
				"format": ["Factura POS con QR"],
				"key": ["secret-token"],
				"no_letterhead": ["1"],
			},
		)
		utils.get_url.assert_called_once_with(allow_header_override=False)
		frappe.get_doc.assert_called_once_with("POS Invoice", invoice.name)

	def test_short_link_rejects_missing_expired_or_cancelled_share(self):
		module, _, _ = load_module(FakeInvoice(), share_exists=False)
		self.assertIsNone(module.resolve_pos_receipt_url("secret-token"))

		module, _, _ = load_module(FakeInvoice(), share_expiry="2026-11-29")
		self.assertIsNone(module.resolve_pos_receipt_url("secret-token"))

		module, _, _ = load_module(FakeInvoice(docstatus=2))
		self.assertIsNone(module.resolve_pos_receipt_url("secret-token"))

		module, _, _ = load_module(FakeInvoice(), print_format_available=False)
		self.assertIsNone(module.resolve_pos_receipt_url("secret-token"))

	def test_public_route_issues_server_redirect_and_returns_404_for_unknown_key(self):
		module, frappe, _ = load_module(FakeInvoice())
		frappe.Redirect = type("Redirect", (Exception,), {})
		frappe.PageDoesNotExistError = type("PageDoesNotExistError", (Exception,), {})
		frappe.form_dict = {"key": "secret-token"}
		frappe.local = types.SimpleNamespace(flags=types.SimpleNamespace(redirect_location=None))
		with mock.patch.dict(
			sys.modules, {"frappe": frappe, "retail_tools.utils.pos_invoice_share": module}
		):
			spec = importlib.util.spec_from_file_location("pos_receipt_route_under_test", ROUTE_PATH)
			page = importlib.util.module_from_spec(spec)
			spec.loader.exec_module(page)
		self.assertEqual(page.no_cache, 1)
		with self.assertRaises(frappe.Redirect) as redirect:
			page.get_context({})
		self.assertEqual(redirect.exception.args, (302,))
		self.assertEqual(
			urlparse(frappe.local.flags.redirect_location).path, "/printview"
		)

		frappe.form_dict["key"] = "unknown"
		with self.assertRaises(frappe.PageDoesNotExistError):
			page.get_context({})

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

	def test_missing_80mm_format_blocks_share_before_creating_key(self):
		invoice = FakeInvoice()
		module, _, _ = load_module(invoice, print_format_available=False)
		with self.assertRaises(ValueError):
			module.get_pos_invoice_share(invoice.name)
		self.assertIsNone(invoice.key_expiry)


if __name__ == "__main__":
	unittest.main()
