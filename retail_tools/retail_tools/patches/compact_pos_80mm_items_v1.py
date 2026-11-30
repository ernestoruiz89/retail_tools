"""Switch the 80 mm POS receipt items to a compact two-line layout."""

from retail_tools.setup import compact_existing_80mm_receipt_items


def execute():
	compact_existing_80mm_receipt_items()
