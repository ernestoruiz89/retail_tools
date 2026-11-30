"""Increase the existing 80 mm POS receipt text once during migration."""

from retail_tools.setup import enlarge_existing_80mm_receipt_fonts


def execute():
	enlarge_existing_80mm_receipt_fonts()
