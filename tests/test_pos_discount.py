"""POS discount approval stays tied to the cashier and invoice contents."""

import base64
import hashlib
import hmac
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path
from unittest import mock


MODULE_PATH = Path(__file__).resolve().parents[1] / "retail_tools/utils/pos_discount.py"


class Invoice(dict):
	@property
	def doctype(self):
		return self["doctype"]


def invoice_data():
	return Invoice({
		"doctype": "POS Invoice",
		"is_pos": 1,
		"company": "Punto Accesorios",
		"pos_profile": "Caja",
		"customer": "Cliente Genérico",
		"currency": "NIO",
		"apply_discount_on": "Grand Total",
		"additional_discount_percentage": 10,
		"discount_amount": 100,
		"items": [{
			"item_code": "CADENA-1", "uom": "Unidad", "qty": 2,
			"rate": 500, "discount_percentage": 0,
		}],
	})


def load_module(settings=None, secret="clavé segura", user="cajero@example.com"):
	settings = settings if settings is not None else {"require_pos_discount_password": "1"}
	fake_frappe = types.ModuleType("frappe")
	fake_utils = types.ModuleType("frappe.utils")
	fake_password = types.ModuleType("frappe.utils.password")
	fake_limiter = types.ModuleType("frappe.rate_limiter")
	fake_frappe._ = lambda text: text
	fake_frappe.PermissionError = PermissionError
	fake_frappe.session = types.SimpleNamespace(user=user)
	fake_frappe.whitelist = lambda: lambda function: function
	fake_frappe.throw = lambda message, error=ValueError: (_ for _ in ()).throw(error(message))
	fake_frappe.db = types.SimpleNamespace(
		get_single_value=lambda doctype, field: settings.get(field)
	)
	fake_frappe.get_meta = lambda doctype: types.SimpleNamespace(has_field=lambda field: True)
	fake_frappe.get_single = lambda doctype: types.SimpleNamespace(
		get_password=lambda field, raise_exception=False: secret
	)
	fake_utils.cint = lambda value: int(value or 0)
	fake_limiter.rate_limit = lambda **kwargs: lambda function: function

	def encrypt(value):
		body = value.encode("utf-8")
		signature = hmac.new(b"test-site-key", body, hashlib.sha256).digest()
		return base64.urlsafe_b64encode(signature + body).decode("ascii")

	def decrypt(value):
		raw = base64.urlsafe_b64decode(value.encode("ascii"))
		if not hmac.compare_digest(raw[:32], hmac.new(b"test-site-key", raw[32:], hashlib.sha256).digest()):
			raise ValueError("invalid token")
		return raw[32:].decode("utf-8")

	fake_password.encrypt = encrypt
	fake_password.decrypt = decrypt
	with mock.patch.dict(sys.modules, {
		"frappe": fake_frappe,
		"frappe.utils": fake_utils,
		"frappe.utils.password": fake_password,
		"frappe.rate_limiter": fake_limiter,
	}):
		spec = importlib.util.spec_from_file_location("pos_discount_under_test", MODULE_PATH)
		module = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(module)
	return module, fake_frappe


class PosDiscountTest(unittest.TestCase):
	def test_password_approval_allows_unchanged_invoice_to_submit(self):
		module, _ = load_module()
		invoice = invoice_data()
		token = module.approve_pos_discount("clavé segura", json.dumps(invoice))
		invoice[module.APPROVAL_FIELD] = token
		module.validate_pos_discount_approval(invoice)

	def test_wrong_password_or_missing_token_rejects_discount(self):
		module, _ = load_module()
		invoice = invoice_data()
		with self.assertRaises(PermissionError):
			module.approve_pos_discount("incorrecta", json.dumps(invoice))
		with self.assertRaisesRegex(ValueError, "Apruebe el descuento"):
			module.validate_pos_discount_approval(invoice)

	def test_invoice_changes_user_change_and_password_rotation_invalidate_approval(self):
		module, frappe = load_module()
		invoice = invoice_data()
		invoice[module.APPROVAL_FIELD] = module.approve_pos_discount("clavé segura", json.dumps(invoice))
		for change in (
			lambda doc: doc.update(additional_discount_percentage=15),
			lambda doc: doc["items"][0].update(qty=3),
			lambda doc: doc.update(customer="Otro cliente"),
		):
			changed = Invoice(json.loads(json.dumps(invoice)))
			change(changed)
			with self.assertRaises(ValueError):
				module.validate_pos_discount_approval(changed)

		frappe.session.user = "otro@example.com"
		with self.assertRaises(ValueError):
			module.validate_pos_discount_approval(invoice)
		frappe.session.user = "cajero@example.com"
		module._approval_password = lambda: "otra clave"
		with self.assertRaises(ValueError):
			module.validate_pos_discount_approval(invoice)

	def test_approval_expires_and_tampered_token_is_rejected(self):
		module, _ = load_module()
		invoice = invoice_data()
		with mock.patch.object(module.time, "time", return_value=1000):
			invoice[module.APPROVAL_FIELD] = module.approve_pos_discount("clavé segura", json.dumps(invoice))
		with mock.patch.object(module.time, "time", return_value=3000):
			with self.assertRaises(ValueError):
				module.validate_pos_discount_approval(invoice)
		invoice[module.APPROVAL_FIELD] += "tampered"
		with self.assertRaises(ValueError):
			module.validate_pos_discount_approval(invoice)

	def test_password_check_off_allows_discount_without_approval(self):
		module, _ = load_module(settings={"require_pos_discount_password": "0"})
		invoice = invoice_data()
		self.assertEqual(module.approve_pos_discount("", json.dumps(invoice)), "")
		module.validate_pos_discount_approval(invoice)

	def test_unmigrated_settings_do_not_block_pos_submission(self):
		module, frappe = load_module()
		frappe.get_meta = lambda doctype: types.SimpleNamespace(has_field=lambda field: False)
		module.validate_pos_discount_approval(invoice_data())

	def test_sales_invoice_outside_pos_is_unaffected(self):
		module, _ = load_module()
		invoice = invoice_data()
		invoice.update(doctype="Sales Invoice", is_pos=0)
		module.validate_pos_discount_approval(invoice)
		invoice.update(is_pos=1, is_consolidated=1)
		module.validate_pos_discount_approval(invoice)


if __name__ == "__main__":
	unittest.main()
