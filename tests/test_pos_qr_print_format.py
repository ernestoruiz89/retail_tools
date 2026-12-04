"""Tests for Retail Tools Settings, POS QR helper, and editable POS Invoice Print Format."""

import importlib
import json
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1] / "retail_tools"


class PosQrPrintFormatTest(unittest.TestCase):
	def test_normalize_qr_url(self):
		from retail_tools.utils.qr import normalize_qr_url

		self.assertEqual(normalize_qr_url(""), "")
		self.assertEqual(normalize_qr_url(None), "")
		self.assertEqual(
			normalize_qr_url("https://www.instagram.com/puntoaccesorios/"),
			"https://www.instagram.com/puntoaccesorios/",
		)
		self.assertEqual(
			normalize_qr_url("www.puntoaccesorios.com"),
			"https://www.puntoaccesorios.com",
		)
		self.assertEqual(
			normalize_qr_url("https://wa.me/50588888888"),
			"https://wa.me/50588888888",
		)
		with self.assertRaises(ValueError):
			normalize_qr_url("not a url")
		with self.assertRaises(ValueError):
			normalize_qr_url("ftp://example.com")

	def test_retail_tools_settings_doctype_schema(self):
		path = APP / "retail_tools/doctype/retail_tools_settings/retail_tools_settings.json"
		doc = json.loads(path.read_text(encoding="utf-8"))
		self.assertEqual(doc["name"], "Retail Tools Settings")
		self.assertEqual(doc["issingle"], 1)
		fieldnames = {f["fieldname"] for f in doc["fields"]}
		self.assertTrue({
			"qr_url", "qr_subtitle", "qr_label", "pos_footer_message",
			"hide_pos_email_receipt", "enable_pos_whatsapp_link",
			"show_pos_shipping_button", "pos_shipping_item",
			"show_newest_cart_item_first", "show_pos_item_codes",
			"allow_pos_discount_without_profile_permission", "require_pos_discount_password",
			"pos_discount_password",
		}.issubset(fieldnames))
		fields = {field["fieldname"]: field for field in doc["fields"]}
		self.assertEqual(fields["hide_pos_email_receipt"]["default"], "0")
		self.assertEqual(fields["enable_pos_whatsapp_link"]["default"], "1")
		self.assertEqual(fields["show_pos_shipping_button"]["default"], "1")
		self.assertEqual(fields["show_newest_cart_item_first"]["default"], "1")
		self.assertEqual(fields["show_pos_item_codes"]["default"], "0")
		self.assertEqual(fields["pos_shipping_item"]["fieldtype"], "Link")
		self.assertEqual(fields["pos_shipping_item"]["options"], "Item")
		self.assertEqual(fields["pos_shipping_item"]["default"], "E001")
		self.assertEqual(fields["allow_pos_discount_without_profile_permission"]["default"], "0")
		self.assertEqual(fields["require_pos_discount_password"]["default"], "0")
		self.assertEqual(fields["pos_discount_password"]["fieldtype"], "Password")
		self.assertEqual(fields["pos_discount_password"]["depends_on"], "eval:doc.require_pos_discount_password")
		roles = {p["role"] for p in doc["permissions"]}
		self.assertIn("System Manager", roles)
		self.assertIn("RT Cajero", roles)
		self.assertIn("RT Responsable de Tienda", roles)

	def test_discount_password_is_required_only_when_the_option_is_enabled(self):
		from retail_tools.retail_tools.doctype.retail_tools_settings import retail_tools_settings

		settings = types.SimpleNamespace(
			require_pos_discount_password=1,
			pos_discount_password="",
			get_password=lambda field, raise_exception=False: None,
			qr_url="", qr_subtitle="", qr_label="",
		)
		with (
			mock.patch.object(retail_tools_settings, "_", side_effect=lambda text: text),
			mock.patch.object(retail_tools_settings.frappe, "throw", side_effect=ValueError),
		):
			with self.assertRaises(ValueError):
				retail_tools_settings.RetailToolsSettings.validate(settings)

		settings.pos_discount_password = "********"
		settings.get_password = lambda field, raise_exception=False: "clave guardada"
		retail_tools_settings.RetailToolsSettings.validate(settings)
		settings.require_pos_discount_password = 0
		settings.pos_discount_password = ""
		retail_tools_settings.RetailToolsSettings.validate(settings)

	def test_get_pos_qr_context_reads_settings(self):
		from retail_tools.utils import qr

		fake_frappe = types.ModuleType("frappe")
		fake_frappe.db = types.SimpleNamespace(
			exists=lambda dt, name: dt == "DocType" and name == "Retail Tools Settings",
			get_singles_dict=lambda dt: {
				"qr_url": "https://www.puntoaccesorios.com",
				"qr_subtitle": "www.puntoaccesorios.com",
				"qr_label": "¡Visítanos!",
				"pos_footer_message": "Gracias",
			},
		)

		with (
			mock.patch.dict(sys.modules, {"frappe": fake_frappe}),
			mock.patch.object(qr, "get_qr_data_uri", return_value="data:image/svg+xml;base64,ABC") as mocked_qr,
		):
			ctx = qr.get_pos_qr_context()

		mocked_qr.assert_called_once_with("https://www.puntoaccesorios.com")
		self.assertEqual(ctx["qr_url"], "https://www.puntoaccesorios.com")
		self.assertEqual(ctx["qr_subtitle"], "www.puntoaccesorios.com")
		self.assertEqual(ctx["qr_label"], "¡Visítanos!")
		self.assertEqual(ctx["pos_footer_message"], "Gracias")
		self.assertEqual(ctx["qr_data_uri"], "data:image/svg+xml;base64,ABC")

	def test_print_format_template_uses_jinja_qr_helper(self):
		from retail_tools.utils.pos_print_format import (
			POS_INVOICE_50MM_BOLD_PRINT_FORMAT_CSS,
			POS_INVOICE_50MM_BOLD_PRINT_FORMAT_HTML,
			POS_INVOICE_50MM_BOLD_PRINT_FORMAT_NAME,
			POS_INVOICE_50MM_PRINT_FORMAT_CSS,
			POS_INVOICE_50MM_PRINT_FORMAT_HTML,
			POS_INVOICE_50MM_PRINT_FORMAT_NAME,
			POS_INVOICE_PRINT_FORMAT_CSS,
			POS_INVOICE_PRINT_FORMAT_HTML,
			POS_INVOICE_PRINT_FORMAT_NAME,
		)

		self.assertEqual(POS_INVOICE_PRINT_FORMAT_NAME, "Factura POS con QR")
		self.assertIn("get_pos_qr_context()", POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertIn("rt.qr_data_uri", POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertIn("Item Barcode", POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertIn("Loyalty Point Entry", POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertIn("Saldo disponible:", POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertNotIn("frappe.utils.get_fullname", POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertIn("rt-pos-qr-img", POS_INVOICE_PRINT_FORMAT_CSS)
		self.assertIn("size: 80mm auto;", POS_INVOICE_PRINT_FORMAT_CSS)
		self.assertIn(".rt-pos-ticket {\n\tfont-family: 'Courier New', Courier, monospace;\n\tfont-size: 12px;", POS_INVOICE_PRINT_FORMAT_CSS)
		self.assertIn('<div class="rt-pos-item-name">{{ item.item_name }}</div>', POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertIn('class="rt-pos-item-calc"', POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertIn('x {{ item.get_formatted("rate") }}', POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertNotIn('<table class="rt-pos-items">', POS_INVOICE_PRINT_FORMAT_HTML)
		self.assertIn(".rt-pos-item-calc {", POS_INVOICE_PRINT_FORMAT_CSS)

		self.assertEqual(POS_INVOICE_50MM_PRINT_FORMAT_NAME, "Factura POS con QR 50mm")
		self.assertIn("get_pos_qr_context()", POS_INVOICE_50MM_PRINT_FORMAT_HTML)
		self.assertIn("rt.qr_data_uri", POS_INVOICE_50MM_PRINT_FORMAT_HTML)
		self.assertIn("Item Barcode", POS_INVOICE_50MM_PRINT_FORMAT_HTML)
		self.assertIn("Loyalty Point Entry", POS_INVOICE_50MM_PRINT_FORMAT_HTML)
		self.assertNotIn("frappe.utils.get_fullname", POS_INVOICE_50MM_PRINT_FORMAT_HTML)
		self.assertIn("size: 50mm auto;", POS_INVOICE_50MM_PRINT_FORMAT_CSS)
		self.assertIn("rt-pos50-qr-img", POS_INVOICE_50MM_PRINT_FORMAT_CSS)

		self.assertEqual(POS_INVOICE_50MM_BOLD_PRINT_FORMAT_NAME, "Factura POS con QR 50mm Negrita")
		self.assertIn("get_pos_qr_context()", POS_INVOICE_50MM_BOLD_PRINT_FORMAT_HTML)
		self.assertIn("rt.qr_data_uri", POS_INVOICE_50MM_BOLD_PRINT_FORMAT_HTML)
		self.assertIn("Item Barcode", POS_INVOICE_50MM_BOLD_PRINT_FORMAT_HTML)
		self.assertIn("Loyalty Point Entry", POS_INVOICE_50MM_BOLD_PRINT_FORMAT_HTML)
		self.assertNotIn("frappe.utils.get_fullname", POS_INVOICE_50MM_BOLD_PRINT_FORMAT_HTML)
		self.assertIn("font-weight: 700;", POS_INVOICE_50MM_BOLD_PRINT_FORMAT_CSS)
		self.assertIn("width: 46mm !important;", POS_INVOICE_50MM_BOLD_PRINT_FORMAT_CSS)

	def test_hooks_registers_jinja_methods(self):
		from retail_tools import hooks

		self.assertIn("retail_tools.utils.qr.get_pos_qr_context", hooks.jinja["methods"])
		self.assertIn("retail_tools.utils.qr.get_qr_data_uri", hooks.jinja["methods"])

	def test_setup_pos_invoice_print_format_is_editable_and_idempotent(self):
		inserted = []

		class FakeDoc:
			def __init__(self, payload):
				self.payload = payload

			def insert(self, ignore_permissions=False):
				inserted.append((self.payload, ignore_permissions))

		fake_frappe = types.ModuleType("frappe")
		fake_custom_field = types.ModuleType("frappe.custom.doctype.custom_field.custom_field")
		fake_custom_field.create_custom_fields = lambda *a, **kw: None
		fake_utils = types.ModuleType("frappe.utils")
		fake_utils.cint = int

		existing_formats = set()
		fake_frappe.db = types.SimpleNamespace(
			exists=lambda dt, name: True if dt == "DocType" else (name in existing_formats)
		)
		fake_frappe.get_doc = lambda payload: FakeDoc(payload)

		with mock.patch.dict(
			sys.modules,
			{
				"frappe": fake_frappe,
				"frappe.custom": types.ModuleType("frappe.custom"),
				"frappe.custom.doctype": types.ModuleType("frappe.custom.doctype"),
				"frappe.custom.doctype.custom_field": types.ModuleType("frappe.custom.doctype.custom_field"),
				"frappe.custom.doctype.custom_field.custom_field": fake_custom_field,
				"frappe.utils": fake_utils,
			},
		):
			sys.modules.pop("retail_tools.setup", None)
			setup = importlib.import_module("retail_tools.setup")

			# Both paper widths have a regular and a bold editable format.
			setup.setup_pos_invoice_print_format()
			self.assertEqual(len(inserted), 4)
			names = [p["name"] for p, _ in inserted]
			self.assertEqual(
				names,
				["Factura POS con QR", "Factura POS con QR 80mm Negrita", "Factura POS con QR 50mm", "Factura POS con QR 50mm Negrita"],
			)
			for payload, ignore_perm in inserted:
				self.assertTrue(ignore_perm)
				self.assertEqual(payload["doc_type"], "POS Invoice")
				self.assertEqual(payload["standard"], "No")
				self.assertEqual(payload["custom_format"], 1)
				existing_formats.add(payload["name"])
			self.assertEqual(inserted[0][0]["font_size"], 12)

			# Second run does NOT overwrite user edits
			setup.setup_pos_invoice_print_format()
			self.assertEqual(len(inserted), 4)

	def test_existing_80mm_layout_upgrades_keep_other_edits_and_are_idempotent(self):
		from retail_tools.utils.pos_print_format import POS_INVOICE_80MM_LEGACY_ITEMS_HTML

		fake_frappe = types.ModuleType("frappe")
		fake_custom_field = types.ModuleType("frappe.custom.doctype.custom_field.custom_field")
		fake_custom_field.create_custom_fields = lambda *args, **kwargs: None
		fake_utils = types.ModuleType("frappe.utils")
		fake_utils.cint = int

		class FakePrintFormat:
			doc_type = "POS Invoice"
			css = (
				".custom.rt-pos-ticket { font-size: 11px; }\n"
				".rt-pos-ticket { font-size: 11px; color: red; }\n"
				".rt-pos-items { font-size: 10px; }"
			)
			font_size = 11
			saves = 0

			def save(self, ignore_permissions=False):
				self.saves += 1
				self.saved_with_ignore_permissions = ignore_permissions

		print_format = FakePrintFormat()
		fake_frappe.db = types.SimpleNamespace(exists=lambda dt, name: dt == "Print Format")
		fake_frappe.get_doc = mock.Mock(return_value=print_format)

		with mock.patch.dict(
			sys.modules,
			{
				"frappe": fake_frappe,
				"frappe.custom": types.ModuleType("frappe.custom"),
				"frappe.custom.doctype": types.ModuleType("frappe.custom.doctype"),
				"frappe.custom.doctype.custom_field": types.ModuleType("frappe.custom.doctype.custom_field"),
				"frappe.custom.doctype.custom_field.custom_field": fake_custom_field,
				"frappe.utils": fake_utils,
			},
		):
			sys.modules.pop("retail_tools.setup", None)
			setup = importlib.import_module("retail_tools.setup")

			setup.enlarge_existing_80mm_receipt_fonts()
			self.assertIn(".custom.rt-pos-ticket { font-size: 11px; }", print_format.css)
			self.assertIn(".rt-pos-ticket { font-size: 12px; color: red; }", print_format.css)
			self.assertIn(".rt-pos-items { font-size: 11px; }", print_format.css)
			self.assertEqual(print_format.font_size, 12)
			self.assertEqual(print_format.saves, 1)
			self.assertTrue(print_format.saved_with_ignore_permissions)
			fake_frappe.get_doc.assert_called_once_with("Print Format", "Factura POS con QR")

			setup.enlarge_existing_80mm_receipt_fonts()
			self.assertEqual(print_format.saves, 1)

			print_format.html = "<header>Personalizado</header>\n" + POS_INVOICE_80MM_LEGACY_ITEMS_HTML + "\n<footer>Fin</footer>"
			setup.compact_existing_80mm_receipt_items()
			self.assertIn("<header>Personalizado</header>", print_format.html)
			self.assertIn('<div class="rt-pos-item-name">{{ item.item_name }}</div>', print_format.html)
			self.assertNotIn('<table class="rt-pos-items">', print_format.html)
			self.assertIn("<footer>Fin</footer>", print_format.html)
			self.assertIn(".rt-pos-item-calc {", print_format.css)
			self.assertIn("color: red;", print_format.css)
			self.assertEqual(print_format.saves, 2)

			setup.compact_existing_80mm_receipt_items()
			self.assertEqual(print_format.saves, 2)

	def test_80mm_upgrades_are_registered_as_one_time_patches(self):
		patches = (APP / "patches.txt").read_text(encoding="utf-8")
		font_patch = "retail_tools.retail_tools.patches.enlarge_pos_80mm_fonts_v1"
		layout_patch = "retail_tools.retail_tools.patches.compact_pos_80mm_items_v1"
		self.assertIn(font_patch, patches)
		self.assertIn(layout_patch, patches)
		self.assertLess(patches.index(font_patch), patches.index(layout_patch))

	def test_cashier_patch_preserves_custom_html_and_runs_once(self):
		from retail_tools.utils.pos_print_format import POS_INVOICE_PRINT_FORMAT_HTML

		module = "retail_tools.retail_tools.patches.fix_pos_receipt_cashier_v1"
		self.assertIn(module, (APP / "patches.txt").read_text().splitlines())
		legacy = "{{ frappe.utils.get_fullname(doc.owner) }}"
		current = '{{ frappe.db.get_value("User", doc.owner, "full_name") or doc.owner }}'
		self.assertIn(current, POS_INVOICE_PRINT_FORMAT_HTML)
		receipt = mock.Mock(doc_type="POS Invoice", html=f"<header>Mi tienda</header>{legacy}")
		frappe = mock.Mock()
		frappe.get_doc.return_value = receipt
		with mock.patch.dict(sys.modules, {"frappe": frappe}):
			patch = importlib.import_module(module)
			patch.execute()
			patch.execute()
		self.assertEqual(receipt.html, f"<header>Mi tienda</header>{current}")
		receipt.save.assert_called_once_with(ignore_permissions=True)


if __name__ == "__main__":
	unittest.main()
