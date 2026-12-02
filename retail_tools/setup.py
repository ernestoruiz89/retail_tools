# Copyright (c) 2026, Ernesto Ruiz and contributors
# For license information, please see license.txt

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint

RT_ROLES = (
	"RT Cajero",
	"RT Responsable de Tienda",
	"RT Contador",
	"RT Socio",
	"RT Administrador de Sistema",
)

PERM_FLAGS = (
	"read",
	"write",
	"create",
	"delete",
	"submit",
	"cancel",
	"amend",
	"report",
	"export",
	"import",
	"share",
	"print",
	"email",
)

# Permisos granulares por Rol RT según matriz de roles de tienda
ROLE_PERMISSIONS_MATRIX: dict[str, dict[str, dict[str, int]]] = {
	# 1. Cajero Pos User:
	# - Crear, Devolución, imprimir Facturación POS
	# - Registrar Cierre de caja
	# - Visualizar producto herramienta detail
	# - Crear modificar cliente
	"RT Cajero": {
		"POS Invoice": {"read": 1, "write": 1, "create": 1, "submit": 1, "print": 1, "email": 1, "report": 1},
		"Sales Invoice": {"read": 1, "write": 1, "create": 1, "submit": 1, "print": 1, "email": 1, "report": 1},
		"POS Opening Entry": {"read": 1, "write": 1, "create": 1, "submit": 1, "print": 1, "report": 1},
		"POS Closing Entry": {"read": 1, "write": 1, "create": 1, "submit": 1, "print": 1, "report": 1},
		"POS Profile": {"read": 1},
		"POS Settings": {"read": 1},
		"Mode of Payment": {"read": 1},
		"Payment Entry": {"read": 1, "write": 1, "create": 1, "submit": 1, "print": 1},
		"Sales Taxes and Charges Template": {"read": 1},
		"Item Tax Template": {"read": 1},
		"Tax Category": {"read": 1},
		"Pricing Rule": {"read": 1},
		"Account": {"read": 1},
		"Cost Center": {"read": 1},
		"Currency": {"read": 1},
		"Item": {"read": 1},
		"Item Price": {"read": 1},
		"Price List": {"read": 1},
		"Item Group": {"read": 1},
		"UOM": {"read": 1},
		"Brand": {"read": 1},
		"Bin": {"read": 1},
		"Warehouse": {"read": 1},
		"Batch": {"read": 1},
		"Serial No": {"read": 1},
		"Customer": {"read": 1, "write": 1, "create": 1, "print": 1, "report": 1},
		"Customer Group": {"read": 1},
		"Territory": {"read": 1},
		"Address": {"read": 1, "write": 1, "create": 1},
		"Contact": {"read": 1, "write": 1, "create": 1},
		"Company": {"read": 1},
		"Stock Settings": {"read": 1},
		"Loyalty Program": {"read": 1},
		"Loyalty Point Entry": {"read": 1, "report": 1},
	},
	# 2. Responsable de tienda (Stock User, Purchase User y POS Manager):
	# - Crear, Devolución, imprimir Facturación POS
	# - Gestionar factura POS
	# - Gestionar Cierre de caja
	# - Visualizar producto herramienta detail
	# - Gestionar productos, importar categorías, tipo producto
	# - Gestionar importar lista de precios
	# - Gestionar, Importar facturas de compra
	# - Generador de código de barra
	# - Gestionar gastos
	# - Visualizar reportes financieros
	# - Gestionar clientes
	"RT Responsable de Tienda": {
		"POS Invoice": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "email": 1, "report": 1, "export": 1,
		},
		"Sales Invoice": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "email": 1, "report": 1, "export": 1,
		},
		"POS Opening Entry": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "report": 1,
		},
		"POS Closing Entry": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "report": 1, "export": 1,
		},
		"POS Profile": {"read": 1, "write": 1, "create": 1, "report": 1},
		"POS Settings": {"read": 1, "write": 1},
		"Mode of Payment": {"read": 1},
		"Sales Taxes and Charges Template": {"read": 1},
		"Purchase Taxes and Charges Template": {"read": 1},
		"Item Tax Template": {"read": 1},
		"Tax Category": {"read": 1},
		"Currency": {"read": 1},
		"Item": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "import": 1, "export": 1, "print": 1, "report": 1,
		},
		"Item Group": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "import": 1, "export": 1, "report": 1,
		},
		"UOM": {"read": 1, "write": 1, "create": 1, "import": 1, "export": 1, "report": 1},
		"Brand": {"read": 1, "write": 1, "create": 1, "import": 1, "export": 1, "report": 1},
		"Price List": {"read": 1, "write": 1, "create": 1, "import": 1, "export": 1, "report": 1},
		"Item Price": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "import": 1, "export": 1, "report": 1,
		},
		"Pricing Rule": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Purchase Invoice": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"import": 1, "export": 1, "print": 1, "email": 1, "report": 1,
		},
		"Purchase Order": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1, "print": 1, "report": 1,
		},
		"Purchase Receipt": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1, "print": 1, "report": 1,
		},
		"Supplier": {"read": 1, "write": 1, "create": 1, "import": 1, "export": 1, "report": 1},
		"Supplier Group": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Stock Entry": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "report": 1, "export": 1,
		},
		"Stock Reconciliation": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "report": 1, "export": 1,
		},
		"Delivery Note": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1, "print": 1, "report": 1,
		},
		"Material Request": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1, "print": 1, "report": 1,
		},
		"Bin": {"read": 1, "report": 1, "export": 1},
		"Stock Ledger Entry": {"read": 1, "report": 1, "export": 1},
		"Warehouse": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Batch": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Serial No": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Payment Entry": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "report": 1, "export": 1,
		},
		"Journal Entry": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "report": 1, "export": 1,
		},
		"Account": {"read": 1, "report": 1},
		"Cost Center": {"read": 1, "report": 1},
		"GL Entry": {"read": 1, "report": 1, "export": 1},
		"Customer": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "import": 1, "export": 1, "print": 1, "report": 1,
		},
		"Customer Group": {"read": 1, "write": 1, "create": 1, "import": 1, "export": 1, "report": 1},
		"Territory": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Address": {"read": 1, "write": 1, "create": 1, "delete": 1},
		"Contact": {"read": 1, "write": 1, "create": 1, "delete": 1},
		"Data Import": {"read": 1, "write": 1, "create": 1, "submit": 1, "report": 1},
		"File": {"read": 1, "write": 1, "create": 1},
		"Company": {"read": 1, "report": 1},
		"Stock Settings": {"read": 1},
		"Loyalty Program": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Loyalty Point Entry": {"read": 1, "report": 1, "export": 1},
	},
	# 3. Contador:
	# - Gestionar la contabilidad
	# - Visualizar reportes de venta
	"RT Contador": {
		"Account": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "import": 1, "export": 1, "print": 1, "report": 1,
		},
		"Journal Entry": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"import": 1, "export": 1, "print": 1, "email": 1, "report": 1,
		},
		"Payment Entry": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"import": 1, "export": 1, "print": 1, "email": 1, "report": 1,
		},
		"Sales Invoice": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"import": 1, "export": 1, "print": 1, "email": 1, "report": 1,
		},
		"Purchase Invoice": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"import": 1, "export": 1, "print": 1, "email": 1, "report": 1,
		},
		"POS Invoice": {"read": 1, "print": 1, "report": 1, "export": 1},
		"POS Closing Entry": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1,
			"print": 1, "report": 1, "export": 1,
		},
		"POS Opening Entry": {"read": 1, "print": 1, "report": 1},
		"GL Entry": {"read": 1, "report": 1, "export": 1, "print": 1},
		"Cost Center": {"read": 1, "write": 1, "create": 1, "report": 1, "export": 1},
		"Fiscal Year": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Period Closing Voucher": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "amend": 1, "print": 1, "report": 1,
		},
		"Bank Account": {"read": 1, "write": 1, "create": 1, "report": 1},
		"Bank Transaction": {
			"read": 1, "write": 1, "create": 1, "submit": 1, "cancel": 1, "report": 1, "import": 1,
		},
		"Mode of Payment": {"read": 1, "write": 1, "create": 1},
		"Sales Taxes and Charges Template": {"read": 1, "write": 1, "create": 1},
		"Purchase Taxes and Charges Template": {"read": 1, "write": 1, "create": 1},
		"Item Tax Template": {"read": 1, "write": 1, "create": 1},
		"Tax Category": {"read": 1, "write": 1, "create": 1},
		"Tax Rule": {"read": 1, "write": 1, "create": 1},
		"Currency": {"read": 1},
		"Customer": {"read": 1, "write": 1, "create": 1, "report": 1, "export": 1},
		"Customer Group": {"read": 1},
		"Territory": {"read": 1},
		"Supplier": {"read": 1, "write": 1, "create": 1, "report": 1, "export": 1},
		"Supplier Group": {"read": 1},
		"Item": {"read": 1, "write": 1, "create": 1, "report": 1, "export": 1},
		"Item Group": {"read": 1},
		"UOM": {"read": 1},
		"Brand": {"read": 1},
		"Item Price": {"read": 1, "write": 1, "create": 1, "report": 1, "export": 1},
		"Price List": {"read": 1, "report": 1},
		"Stock Ledger Entry": {"read": 1, "report": 1, "export": 1},
		"Bin": {"read": 1, "report": 1, "export": 1},
		"Warehouse": {"read": 1, "report": 1},
		"File": {"read": 1, "write": 1, "create": 1},
		"Company": {"read": 1, "report": 1},
		"Stock Settings": {"read": 1},
		"Asset": {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"import": 1, "export": 1, "print": 1, "email": 1, "report": 1,
		},
		"Loyalty Program": {"read": 1, "report": 1},
		"Loyalty Point Entry": {"read": 1, "report": 1, "export": 1},
	},
	# 4. Socio/ReportViewer:
	# - Read only visualizar imprimir reportes de venta, catálogos, financieros
	"RT Socio": {
		dt: {"read": 1, "print": 1, "report": 1, "export": 1}
		for dt in (
			"Sales Invoice",
			"POS Invoice",
			"POS Closing Entry",
			"POS Opening Entry",
			"Sales Order",
			"Delivery Note",
			"Purchase Invoice",
			"Purchase Order",
			"Purchase Receipt",
			"Item",
			"Item Group",
			"Brand",
			"UOM",
			"Item Price",
			"Price List",
			"Bin",
			"Stock Ledger Entry",
			"Warehouse",
			"Stock Entry",
			"Stock Reconciliation",
			"Customer",
			"Customer Group",
			"Territory",
			"Address",
			"Contact",
			"Supplier",
			"Supplier Group",
			"Account",
			"GL Entry",
			"Journal Entry",
			"Payment Entry",
			"Cost Center",
			"Fiscal Year",
			"Currency",
			"Company",
			"Loyalty Program",
			"Loyalty Point Entry",
			"Stock Settings",
		)
	},
	# 5. Administrador de sistema:
	# - Acceso full
	"RT Administrador de Sistema": {
		dt: {
			"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1, "cancel": 1, "amend": 1,
			"report": 1, "export": 1, "import": 1, "share": 1, "print": 1, "email": 1,
		}
		for dt in (
			"POS Invoice",
			"Sales Invoice",
			"POS Opening Entry",
			"POS Closing Entry",
			"POS Profile",
			"POS Settings",
			"Mode of Payment",
			"Sales Taxes and Charges Template",
			"Purchase Taxes and Charges Template",
			"Item Tax Template",
			"Tax Category",
			"Tax Rule",
			"Currency",
			"Item",
			"Item Group",
			"UOM",
			"Brand",
			"Price List",
			"Item Price",
			"Pricing Rule",
			"Purchase Invoice",
			"Purchase Order",
			"Purchase Receipt",
			"Supplier",
			"Supplier Group",
			"Stock Entry",
			"Stock Reconciliation",
			"Delivery Note",
			"Material Request",
			"Bin",
			"Stock Ledger Entry",
			"Warehouse",
			"Batch",
			"Serial No",
			"Payment Entry",
			"Journal Entry",
			"Account",
			"Cost Center",
			"GL Entry",
			"Fiscal Year",
			"Period Closing Voucher",
			"Bank Account",
			"Bank Transaction",
			"Customer",
			"Customer Group",
			"Territory",
			"Address",
			"Contact",
			"Data Import",
			"File",
			"Company",
			"User",
			"Role",
			"Role Profile",
			"Stock Settings",
			"Selling Settings",
			"Buying Settings",
			"Accounts Settings",
			"Asset",
			"Loyalty Program",
			"Loyalty Point Entry",
		)
	},
}

PAGE_ROLES_MAP: dict[str, list[str]] = {
	"item-inspector": [
		"RT Cajero",
		"RT Responsable de Tienda",
		"RT Contador",
		"RT Socio",
		"RT Administrador de Sistema",
	],
	"item-inspector-light": [
		"RT Cajero",
		"RT Responsable de Tienda",
		"RT Contador",
		"RT Socio",
		"RT Administrador de Sistema",
	],
	"customer-lookup": [
		"RT Cajero",
		"RT Responsable de Tienda",
		"RT Contador",
		"RT Socio",
		"RT Administrador de Sistema",
	],
	"catalog-generator": [
		"RT Responsable de Tienda",
		"RT Socio",
		"RT Administrador de Sistema",
	],
	"label-generator": [
		"RT Responsable de Tienda",
		"RT Administrador de Sistema",
	],
	"carga-compras": [
		"RT Responsable de Tienda",
		"RT Contador",
		"RT Administrador de Sistema",
	],
	"store-dashboard": [
		"RT Responsable de Tienda",
		"RT Contador",
		"RT Socio",
		"RT Administrador de Sistema",
	],
}


def after_install():
	setup_custom_fields()
	sync_pages_and_workspace()
	setup_pos_invoice_print_format()
	setup_pos_closing_print_formats()
	setup_roles_and_permissions()
	restore_standard_permissions_for_rt_doctypes()
	frappe.clear_cache()


def after_migrate():
	setup_custom_fields()
	sync_pages_and_workspace()
	setup_pos_invoice_print_format()
	setup_pos_closing_print_formats()
	setup_roles_and_permissions()
	if getattr(frappe.flags, "retail_tools_restore_permissions_after_migrate", False):
		frappe.flags.retail_tools_restore_permissions_after_migrate = False
		restored, doctypes, skipped = restore_standard_permissions_for_rt_doctypes()
		print(f"Retail Tools: restored {restored} more permissions in {len(doctypes)} DocTypes after fixture sync")
		if skipped:
			print("Retail Tools: review customized permissions manually for: " + ", ".join(skipped))
	frappe.clear_cache()


def setup_pos_invoice_print_format():
	"""Create editable POS Invoice Print Formats (80mm and 50mm) with QR if they do not exist yet.

	Created as custom (standard='No') non-default Print Formats so store administrators can edit
	HTML and CSS from ERPNext. Existing formats are not replaced wholesale on migrate.
	"""
	from retail_tools.utils.pos_print_format import POS_INVOICE_PRINT_FORMATS

	if not frappe.db.exists("DocType", "POS Invoice"):
		return

	for name, html, css, font_size in POS_INVOICE_PRINT_FORMATS:
		if frappe.db.exists("Print Format", name):
			continue
		frappe.get_doc(
			{
				"doctype": "Print Format",
				"name": name,
				"doc_type": "POS Invoice",
				"module": "Retail Tools",
				"standard": "No",
				"custom_format": 1,
				"print_format_type": "Jinja",
				"default_print_language": "es",
				"font_size": font_size,
				"margin_top": 0.0,
				"margin_bottom": 0.0,
				"margin_left": 0.0,
				"margin_right": 0.0,
				"page_number": "Hide",
				"html": html,
				"css": css,
				"disabled": 0,
			}
		).insert(ignore_permissions=True)


def setup_pos_closing_print_formats():
	"""Add editable 50 mm POS closing formats without replacing site edits."""
	from retail_tools.utils.pos_closing_print_format import POS_CLOSING_50MM_PRINT_FORMATS

	if not frappe.db.exists("DocType", "POS Closing Entry"):
		return

	for name, html, css, font_size in POS_CLOSING_50MM_PRINT_FORMATS:
		if frappe.db.exists("Print Format", name):
			continue
		frappe.get_doc(
			{
				"doctype": "Print Format",
				"name": name,
				"doc_type": "POS Closing Entry",
				"module": "Retail Tools",
				"standard": "No",
				"custom_format": 1,
				"print_format_type": "Jinja",
				"font_size": font_size,
				"margin_top": 0.0,
				"margin_bottom": 0.0,
				"margin_left": 0.0,
				"margin_right": 0.0,
				"page_number": "Hide",
				"html": html,
				"css": css,
				"disabled": 0,
			}
		).insert(ignore_permissions=True)


def enlarge_existing_80mm_receipt_fonts():
	"""Apply the font increase to existing 80 mm formats without replacing other edits."""
	from retail_tools.utils.pos_print_format import POS_INVOICE_PRINT_FORMAT_NAME, enlarge_80mm_receipt_fonts

	if not frappe.db.exists("Print Format", POS_INVOICE_PRINT_FORMAT_NAME):
		return

	print_format = frappe.get_doc("Print Format", POS_INVOICE_PRINT_FORMAT_NAME)
	if print_format.doc_type != "POS Invoice":
		return

	current_css = print_format.css or ""
	updated_css = enlarge_80mm_receipt_fonts(current_css)
	if updated_css == current_css:
		return

	print_format.css = updated_css
	if cint(print_format.font_size) == 11:
		print_format.font_size = 12
	print_format.save(ignore_permissions=True)


def compact_existing_80mm_receipt_items():
	"""Replace only the original 80 mm item table and retain the rest of the format."""
	from retail_tools.utils.pos_print_format import (
		POS_INVOICE_80MM_COMPACT_ITEMS_CSS,
		POS_INVOICE_PRINT_FORMAT_NAME,
		compact_80mm_receipt_items,
	)

	if not frappe.db.exists("Print Format", POS_INVOICE_PRINT_FORMAT_NAME):
		return

	print_format = frappe.get_doc("Print Format", POS_INVOICE_PRINT_FORMAT_NAME)
	if print_format.doc_type != "POS Invoice":
		return

	current_html = print_format.html or ""
	updated_html = compact_80mm_receipt_items(current_html)
	if updated_html == current_html:
		return

	print_format.html = updated_html
	css = print_format.css or ""
	if ".rt-pos-item-calc" not in css:
		print_format.css = css.rstrip() + "\n\n" + POS_INVOICE_80MM_COMPACT_ITEMS_CSS
	print_format.save(ignore_permissions=True)


def sync_pages_and_workspace():
	for page_module in ("carga_compras", "store_dashboard"):
		try:
			frappe.reload_doc("retail_tools", "page", page_module, force=True)
		except Exception:
			pass
	try:
		frappe.reload_doc("retail_tools", "workspace", "retail_tools", force=True)
	except Exception:
		pass


def setup_custom_fields():
	if not frappe.db.exists("DocType", "Purchase Invoice"):
		return

	custom_fields = {
		"Purchase Invoice": [
			{
				"fieldname": "retail_tools_upload_id",
				"label": "Retail Tools Upload ID",
				"fieldtype": "Data",
				"insert_after": "bill_date",
				"read_only": 1,
				"no_copy": 1,
				"hidden": 1,
				"unique": 1,
			}
		],
		"POS Invoice": [
			{
				"fieldname": "retail_tools_discount_approval",
				"label": "Retail Tools Discount Approval",
				"fieldtype": "Small Text",
				"insert_after": "additional_discount_percentage",
				"read_only": 1,
				"no_copy": 1,
				"hidden": 1,
			},
		],
		"Sales Invoice": [
			{
				"fieldname": "retail_tools_discount_approval",
				"label": "Retail Tools Discount Approval",
				"fieldtype": "Small Text",
				"insert_after": "additional_discount_percentage",
				"read_only": 1,
				"no_copy": 1,
				"hidden": 1,
			},
		],
	}
	create_custom_fields(custom_fields, update=True)


def setup_roles_and_permissions():
	"""Create or update RT Roles, Custom DocPerms, and Page Roles."""
	# 1. Ensure RT Roles exist
	for role_name in RT_ROLES:
		if not frappe.db.exists("Role", role_name):
			frappe.get_doc(
				{
					"doctype": "Role",
					"role_name": role_name,
					"desk_access": 1,
					"is_custom": 1,
					"disabled": 0,
				}
			).insert(ignore_permissions=True)
		else:
			frappe.db.set_value(
				"Role",
				role_name,
				{"desk_access": 1, "disabled": 0},
				update_modified=False,
			)

	# 2. Ensure Custom DocPerm entries for each RT Role and DocType
	for role_name, doctype_perms in ROLE_PERMISSIONS_MATRIX.items():
		for dt_name, perms in doctype_perms.items():
			if not frappe.db.exists("DocType", dt_name):
				continue

			meta = frappe.get_meta(dt_name)
			if cint(meta.istable):
				continue

			is_submittable = bool(cint(meta.is_submittable))
			is_single = bool(cint(meta.issingle))
			allow_import = bool(cint(meta.allow_import))

			normalized_perms = {flag: cint(perms.get(flag, 0)) for flag in PERM_FLAGS}
			if not is_submittable:
				normalized_perms["submit"] = 0
				normalized_perms["cancel"] = 0
				normalized_perms["amend"] = 0
			if is_single:
				normalized_perms["create"] = 0
				normalized_perms["delete"] = 0
				normalized_perms["report"] = 0
				normalized_perms["export"] = 0
				normalized_perms["import"] = 0
			if not allow_import:
				normalized_perms["import"] = 0

			existing_name = frappe.db.get_value(
				"Custom DocPerm",
				{"parent": dt_name, "role": role_name, "permlevel": 0, "if_owner": 0},
				"name",
			)
			if existing_name:
				doc = frappe.get_doc("Custom DocPerm", existing_name)
				changed = False
				for flag, val in normalized_perms.items():
					if cint(doc.get(flag)) != val:
						doc.set(flag, val)
						changed = True
				if changed:
					doc.save(ignore_permissions=True)
			else:
				doc_data = {
					"doctype": "Custom DocPerm",
					"parent": dt_name,
					"parenttype": "DocType",
					"parentfield": "permissions",
					"role": role_name,
					"permlevel": 0,
					"if_owner": 0,
				}
				doc_data.update(normalized_perms)
				frappe.get_doc(doc_data).insert(ignore_permissions=True)

	# 3. Ensure Page Roles for Retail Tools pages
	for page_name, rt_page_roles in PAGE_ROLES_MAP.items():
		if not frappe.db.exists("Page", page_name):
			continue
		page_doc = frappe.get_doc("Page", page_name)
		existing_roles = {row.role for row in page_doc.roles}
		added = False
		for r in rt_page_roles:
			if r not in existing_roles and frappe.db.exists("Role", r):
				page_doc.append("roles", {"role": r})
				existing_roles.add(r)
				added = True
		if added:
			page_doc.save(ignore_permissions=True)

	frappe.db.commit()


def restore_standard_permissions_for_rt_doctypes():
	"""One-time repair for DocTypes whose RT fixtures hide standard permissions.

	Frappe v15 uses Custom DocPerm instead of DocPerm once any custom row exists.
	Only a pristine permission set or one containing exclusively RT roles is
	safe to expand automatically. A site's other custom permission sets are
	left to its administrator.
	"""
	permission_flags = {
		field.fieldname
		for field in frappe.get_meta("Custom DocPerm").fields
		if field.fieldtype == "Check" and field.fieldname != "if_owner"
	}
	restored = 0
	restored_doctypes = []
	skipped_doctypes = []

	rt_doctypes = {dt_name for perms in ROLE_PERMISSIONS_MATRIX.values() for dt_name in perms}
	for dt_name in sorted(rt_doctypes):
		if not frappe.db.exists("DocType", dt_name) or cint(frappe.get_meta(dt_name).istable):
			continue
		standard_perms = frappe.get_all(
			"DocPerm", filters={"parent": dt_name}, fields=["*"], limit_page_length=0
		)
		if not standard_perms:
			continue
		custom_perms = frappe.get_all(
			"Custom DocPerm",
			filters={"parent": dt_name},
			fields=["role", "permlevel", "if_owner"],
			limit_page_length=0,
		)
		custom_keys = {
			(row.role, cint(row.permlevel), cint(row.if_owner)) for row in custom_perms
		}
		missing = [
			row for row in standard_perms
			if (row.role, cint(row.permlevel), cint(row.if_owner)) not in custom_keys
		]
		if not missing:
			continue
		if any(row.role not in RT_ROLES for row in custom_perms):
			skipped_doctypes.append(dt_name)
			continue

		for standard_perm in missing:
			identity = {
				"parent": dt_name,
				"role": standard_perm.role,
				"permlevel": cint(standard_perm.permlevel),
				"if_owner": cint(standard_perm.if_owner),
			}
			data = {
				"doctype": "Custom DocPerm",
				"parenttype": "DocType",
				"parentfield": "permissions",
				**identity,
			}
			data.update(
				{
					flag: cint(standard_perm.get(flag))
					for flag in permission_flags
					if flag in standard_perm
				}
			)
			frappe.get_doc(data).insert(ignore_permissions=True)
			restored += 1

		restored_doctypes.append(dt_name)
		frappe.clear_cache(doctype=dt_name)

	return restored, restored_doctypes, skipped_doctypes
