"""Password approval for order discounts made in the POS."""

import hashlib
import hmac
import json
import time
from decimal import Decimal, InvalidOperation

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint
from frappe.utils.password import decrypt, encrypt


APPROVAL_FIELD = "retail_tools_discount_approval"
APPROVAL_SECONDS = 30 * 60


def _enabled(fieldname: str) -> bool:
	if not frappe.get_meta("Retail Tools Settings").has_field(fieldname):
		return False
	return bool(cint(frappe.db.get_single_value("Retail Tools Settings", fieldname)))


def _approval_password() -> str:
	password = frappe.get_single("Retail Tools Settings").get_password(
		"pos_discount_password", raise_exception=False
	)
	if not password:
		frappe.throw(_("Configure la contraseña de descuentos en Retail Tools Settings."))
	return password


def _decimal(value) -> str:
	try:
		number = Decimal(str(value if value not in (None, "") else 0))
	except (InvalidOperation, ValueError):
		frappe.throw(_("Los importes del descuento o de los productos no son válidos."))
	if not number.is_finite():
		frappe.throw(_("Los importes del descuento o de los productos no son válidos."))
	return "0" if number == 0 else format(number.normalize(), "f")


def _snapshot_digest(source) -> str:
	if source.get("doctype") not in ("POS Invoice", "Sales Invoice"):
		frappe.throw(_("Solo se pueden aprobar descuentos de facturas POS."))
	items = source.get("items")
	if not isinstance(items, list) or not items or len(items) > 1000:
		frappe.throw(_("La factura POS debe contener productos para aprobar el descuento."))
	if any(not hasattr(item, "get") for item in items):
		frappe.throw(_("Los productos de la factura POS no son válidos."))
	percentage = _decimal(source.get("additional_discount_percentage"))
	if not 0 < Decimal(percentage) <= 100:
		frappe.throw(_("El porcentaje de descuento debe ser mayor que cero y no superar 100 %."))

	fields = ("doctype", "company", "pos_profile", "customer", "currency", "apply_discount_on")
	snapshot = {field: str(source.get(field) or "") for field in fields}
	snapshot["additional_discount_percentage"] = percentage
	snapshot["items"] = [
		{
			"item_code": str(item.get("item_code") or ""),
			"uom": str(item.get("uom") or ""),
			"qty": _decimal(item.get("qty")),
			"rate": _decimal(item.get("rate")),
			"discount_percentage": _decimal(item.get("discount_percentage")),
		}
		for item in items
	]
	if any(not item["item_code"] for item in snapshot["items"]):
		frappe.throw(_("Todos los productos deben tener código para aprobar el descuento."))
	canonical = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
	return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@frappe.whitelist()
@rate_limit(limit=10, seconds=60)
def approve_pos_discount(password: str, snapshot: str) -> str:
	"""Verify the configured password and return a short-lived approval token."""
	if frappe.session.user == "Guest":
		frappe.throw(_("Debe iniciar sesión para aprobar un descuento."), frappe.PermissionError)
	if not _enabled("require_pos_discount_password"):
		return ""
	secret = _approval_password()
	if not isinstance(password, str) or not hmac.compare_digest(password.encode("utf-8"), secret.encode("utf-8")):
		frappe.throw(_("Contraseña de descuento incorrecta."), frappe.PermissionError)
	if not isinstance(snapshot, str) or len(snapshot) > 250_000:
		frappe.throw(_("Los datos de la factura POS no son válidos."))
	try:
		data = json.loads(snapshot)
	except ValueError:
		frappe.throw(_("Los datos de la factura POS no son válidos."))
	if not isinstance(data, dict):
		frappe.throw(_("Los datos de la factura POS no son válidos."))

	claims = {
		"user": frappe.session.user,
		"digest": _snapshot_digest(data),
		"secret_digest": hashlib.sha256(secret.encode("utf-8")).hexdigest(),
		"expires_at": int(time.time()) + APPROVAL_SECONDS,
	}
	return encrypt(json.dumps(claims, separators=(",", ":")))


def validate_pos_discount_approval(doc, method=None):
	"""Enforce approval at submission, including invoices changed outside the modal."""
	if doc.get("is_return") or (
		doc.doctype == "Sales Invoice"
		and (not doc.get("is_pos") or not doc.get("pos_profile") or doc.get("is_consolidated"))
	):
		return
	if not _enabled("require_pos_discount_password"):
		return
	if Decimal(_decimal(doc.get("additional_discount_percentage"))) <= 0 and Decimal(
		_decimal(doc.get("discount_amount"))
	) <= 0:
		return

	secret = _approval_password()
	token = doc.get(APPROVAL_FIELD)
	if not isinstance(token, str) or not token:
		frappe.throw(_("Apruebe el descuento con la contraseña en el POS antes de enviar la factura."))
	try:
		claims = json.loads(decrypt(token))
		current = int(time.time())
		valid_time = current <= int(claims.get("expires_at", 0))
	except Exception:
		frappe.throw(_("La aprobación del descuento no es válida. Ingrese la contraseña nuevamente."))

	valid = (
		isinstance(claims, dict)
		and valid_time
		and hmac.compare_digest(
			str(claims.get("user", "")).encode("utf-8"), frappe.session.user.encode("utf-8")
		)
		and hmac.compare_digest(
			str(claims.get("secret_digest", "")), hashlib.sha256(secret.encode("utf-8")).hexdigest()
		)
		and hmac.compare_digest(str(claims.get("digest", "")), _snapshot_digest(doc))
	)
	if not valid:
		frappe.throw(_("La factura cambió o venció la aprobación del descuento. Ingrese la contraseña nuevamente."))
