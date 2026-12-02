# Copyright (c) 2026, Ernesto Ruiz and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from retail_tools.utils.qr import normalize_qr_url


class RetailToolsSettings(Document):
	def validate(self):
		if cint(self.require_pos_discount_password) and (
			not self.pos_discount_password
			or not self.get_password("pos_discount_password", raise_exception=False)
		):
			frappe.throw(_("Configure la contraseña para aprobar descuentos antes de solicitarla en el POS."))
		if self.qr_url:
			try:
				self.qr_url = normalize_qr_url(self.qr_url)
			except ValueError as exc:
				frappe.throw(_(str(exc)))
		if self.qr_subtitle:
			self.qr_subtitle = self.qr_subtitle.strip()
		if self.qr_label:
			self.qr_label = self.qr_label.strip()
