"""Editable thermal POS closing print formats."""

POS_CLOSING_50MM_PRINT_FORMAT_NAME = "Cierre POS 50mm"
POS_CLOSING_50MM_BOLD_PRINT_FORMAT_NAME = "Cierre POS 50mm Negrita"

POS_CLOSING_50MM_PRINT_FORMAT_HTML = (
	'{% include "retail_tools/templates/print_formats/pos_closing_50mm.html" %}'
)

POS_CLOSING_50MM_PRINT_FORMAT_CSS = """@page {
	size: 50mm auto;
	margin: 0;
}
.print-format-gutter {
	padding: 0 !important;
}
.print-format {
	width: 50mm !important;
	max-width: 50mm !important;
	min-height: 0 !important;
	padding: 2mm !important;
	margin: 0 auto !important;
}
.pcr50-ticket {
	font-family: 'Courier New', Courier, monospace;
	font-size: 9.5px;
	line-height: 1.3;
	width: 100%;
	margin: 0;
	padding: 0;
	color: #000;
	background: #fff;
}
.pcr50-ticket * {
	box-sizing: border-box;
}
.pcr50-header {
	text-align: center;
	border-bottom: 1px dashed #000;
	padding-bottom: 5px;
}
.pcr50-company {
	font-size: 11.5px;
	font-weight: bold;
	text-transform: uppercase;
	word-break: break-word;
}
.pcr50-title {
	font-size: 10.5px;
	font-weight: bold;
	margin: 4px 0;
}
.pcr50-meta {
	font-size: 8.5px;
	word-break: break-word;
}
.pcr50-period {
	margin-top: 3px;
}
.pcr50-section {
	border-bottom: 1px dashed #000;
	padding: 5px 0;
}
.pcr50-section-title {
	font-size: 9px;
	font-weight: bold;
	text-align: center;
	text-transform: uppercase;
	margin-bottom: 3px;
}
.pcr50-row {
	display: flex;
	justify-content: space-between;
	align-items: baseline;
	gap: 3px;
	margin: 2px 0;
}
.pcr50-row span:first-child {
	min-width: 0;
	word-break: break-word;
}
.pcr50-row span:last-child {
	text-align: right;
	white-space: nowrap;
}
.pcr50-row.total {
	font-size: 10.5px;
	font-weight: bold;
	border-top: 1px solid #000;
	padding-top: 3px;
	margin-top: 4px;
}
.pcr50-payment,
.pcr50-transaction {
	padding: 4px 0;
}
.pcr50-payment + .pcr50-payment,
.pcr50-transaction + .pcr50-transaction {
	border-top: 1px dotted #999;
}
.pcr50-payment-name,
.pcr50-invoice {
	font-weight: bold;
	word-break: break-word;
}
.pcr50-payment-totals {
	border-top: 1px solid #000;
	padding-top: 3px;
	margin-top: 3px;
}
.pcr50-customer {
	word-break: break-word;
}
.pcr50-return {
	border: 1px solid #000;
	padding: 0 2px;
}
.pcr50-footer {
	text-align: center;
	padding-top: 5px;
}
.pcr50-signature {
	border-top: 1px solid #000;
	margin-top: 22px;
	padding-top: 3px;
}
.pcr50-printed-at {
	font-size: 8px;
	margin-top: 6px;
}
"""

POS_CLOSING_50MM_BOLD_PRINT_FORMAT_CSS = POS_CLOSING_50MM_PRINT_FORMAT_CSS + """
.print-format {
	width: 48mm !important;
	max-width: 48mm !important;
	padding: 1.5mm 3mm 1.5mm 1.5mm !important;
}
.pcr50-ticket {
	font-family: Arial, Helvetica, sans-serif;
	font-size: 10.5px;
	font-weight: 700;
	font-variant-numeric: tabular-nums;
	-webkit-print-color-adjust: exact;
}
.pcr50-ticket * {
	color: #000 !important;
	font-weight: 700;
}
.pcr50-company { font-size: 13px; font-weight: 800; }
.pcr50-title { font-size: 12px; font-weight: 800; }
.pcr50-meta { font-size: 10px; }
.pcr50-section-title { font-size: 10.5px; font-weight: 800; }
.pcr50-row.total { font-size: 12px; font-weight: 800; }
.pcr50-payment-name,
.pcr50-invoice { font-weight: 800; }
.pcr50-printed-at { font-size: 9px; }
"""

POS_CLOSING_50MM_PRINT_FORMATS = (
	(POS_CLOSING_50MM_PRINT_FORMAT_NAME, POS_CLOSING_50MM_PRINT_FORMAT_HTML, POS_CLOSING_50MM_PRINT_FORMAT_CSS, 9),
	(
		POS_CLOSING_50MM_BOLD_PRINT_FORMAT_NAME,
		POS_CLOSING_50MM_PRINT_FORMAT_HTML,
		POS_CLOSING_50MM_BOLD_PRINT_FORMAT_CSS,
		11,
	),
)

POS_CLOSING_80MM_BOLD_PRINT_FORMAT_NAME = "Cierre POS 80mm Negrita"
POS_CLOSING_80MM_BOLD_PRINT_FORMAT_HTML = (
	'{% include "retail_tools/templates/print_formats/pos_closing_80mm_bold.html" %}'
)
POS_CLOSING_80MM_BOLD_PRINT_FORMAT_CSS = """@page { margin: 0; }
.print-format-gutter { padding: 0 !important; }
.print-format {
	box-sizing: border-box;
	width: 80mm !important;
	max-width: 80mm !important;
	min-height: 0 !important;
	margin: 0 auto !important;
	padding: 1mm 3mm !important;
}
.pcr50-ticket {
	font: 700 12px/1.12 Arial, Helvetica, sans-serif;
	font-variant-numeric: tabular-nums;
	color: #000;
	word-wrap: break-word;
}
.pcr50-ticket * { box-sizing: border-box; font-weight: 700; }
.pcr50-header, .pcr50-section-title, .pcr50-footer { text-align: center; }
.pcr50-company { font-size: 15px; }
.pcr50-title { font-size: 14px; }
.pcr50-meta, .pcr50-printed-at { font-size: 11px; }
.pcr50-section { border-top: 1px dashed #000; margin-top: 2px; padding-top: 2px; }
.pcr50-section-title { margin-bottom: 1px; text-transform: uppercase; }
.pcr50-row { display: table; width: 100%; }
.pcr50-row > span { display: table-cell; vertical-align: baseline; }
.pcr50-row > span:last-child { text-align: right; white-space: nowrap; padding-left: 3px; }
.pcr50-row.total, .pcr50-payment-totals { border-top: 1px solid #000; }
.pcr50-payment + .pcr50-payment, .pcr50-transaction + .pcr50-transaction { border-top: 1px dotted #999; }
.pcr50-payment, .pcr50-payment-totals, .pcr50-transaction { padding: 1px 0; page-break-inside: avoid; }
/* Two pairs per line. Suppress the whitespace between inline tables. */
.pcr50-payment, .pcr50-payment-totals { font-size: 0; }
.pcr50-payment-name { font-size: 12px; }
.pcr50-payment .pcr50-row, .pcr50-payment-totals .pcr50-row {
	display: inline-table;
	width: 50%;
	font-size: 11px;
	vertical-align: top;
}
.pcr50-payment .pcr50-row:nth-of-type(even), .pcr50-payment-totals .pcr50-row:nth-of-type(even) {
	padding-right: 5px;
}
.pcr50-payment .pcr50-row span:last-child, .pcr50-payment-totals .pcr50-row span:last-child {
	white-space: normal;
}
.pcr50-transaction .pcr50-row { table-layout: fixed; }
.pcr50-transaction .pcr50-row span:last-child { width: 35%; white-space: normal; }
.pcr50-footer { page-break-inside: avoid; }
.pcr50-signature { border-top: 1px solid #000; margin: 6mm auto 1px; width: 65%; }
"""

POS_CLOSING_PRINT_FORMATS = POS_CLOSING_50MM_PRINT_FORMATS + (
	(
		POS_CLOSING_80MM_BOLD_PRINT_FORMAT_NAME,
		POS_CLOSING_80MM_BOLD_PRINT_FORMAT_HTML,
		POS_CLOSING_80MM_BOLD_PRINT_FORMAT_CSS,
		12,
	),
)
