const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = readFileSync(path.join(__dirname, "../retail_tools/public/js/point_of_sale.js"), "utf8");

async function openPOS(allow_discount_change = 1, overrides = {}, options = {}) {
	const ui = { messages: [], calls: [], approvals: [], rendered: [], classes: new Set(), handlers: {} };
	const doc = {
		doctype: "POS Invoice", name: "new-pos", docstatus: 0, is_return: 0,
		currency: "NIO", apply_discount_on: "Grand Total", grand_total: 1000,
		net_total: 1000, discount_amount: 0, additional_discount_percentage: 0,
		items: [{ item_code: "A" }], ...overrides,
	};
	const native_control = {};
	const totals = {
		button: null,
		querySelector(selector) {
			if (selector === ".add-discount-wrapper") return native_control;
			if (selector === ".rt-pos-discount-btn") return this.button;
			return null;
		},
		insertBefore(button) {
			this.button = button;
			button.remove = () => { this.button = null; };
		},
	};
	const main = {
		querySelector(selector) { return selector === ".cart-totals-section" ? totals : null; },
		classList: { toggle(name, enabled) {
			if (enabled) ui.classes.add(name);
			else ui.classes.delete(name);
		} },
	};
	const cart = {
		show_discount_control() { ui.native_edits = (ui.native_edits || 0) + 1; },
		hide_discount_control(value) { ui.rendered.push(value); },
		update_totals_section() { ui.totals_updated = (ui.totals_updated || 0) + 1; },
	};
	const pos = { frm: { doc, async trigger(name) { ui.triggered = name; } }, settings: { allow_discount_change }, cart };
	const wrapper = { pos, querySelector: (selector) => selector === ".layout-main-section" ? main : null };
	const page = { on_page_load() {} };
	vm.runInNewContext(source, {
		__: (value) => value,
		$: () => ({ on(event, selector, handler) { ui.handlers[selector] = handler; } }),
		document: { createElement: () => ({}) },
		MutationObserver: class { constructor(callback) { ui.rerender = callback; } observe() {} },
		frappe: {
			pages: { "point-of-sale": page },
			dom: { set_style(css) { ui.stylesheet = css; } },
			xcall: async (method, args) => {
				if (method.endsWith("get_pos_receipt_options")) return options;
				if (method.endsWith("approve_pos_discount")) {
					ui.approvals.push(args);
					if (args.password !== "clave segura") throw new Error("invalid approval password");
					return "approved-token";
				}
				return {};
			},
			msgprint(message) { ui.messages.push(message); },
			model: { async set_value(doctype, name, field, value) {
				ui.calls.push([doctype, name, field, value]);
				if (field === "retail_tools_discount_approval") {
					doc[field] = value;
					return;
				}
				doc.additional_discount_percentage = value;
				doc.discount_amount = Math.round(1000 * value) / 100;
				doc.grand_total = 1000 - doc.discount_amount;
			} },
			ui: { Dialog: class {
				constructor(options) {
					this.options = options;
					this.values = Object.fromEntries(options.fields.map((field) => [field.fieldname, field.default]));
					ui.dialog = this;
				}
				show() { this.visible = true; }
				hide() { this.visible = false; }
				get_value(name) { return this.values[name]; }
				async set_value(name, value) {
					this.values[name] = value;
					const field = this.options.fields.find((entry) => entry.fieldname === name);
					if (field.onchange) await field.onchange.call({ get_value: () => value });
				}
				async edit(name, value) { await this.set_value(name, value); }
				async apply() { await this.options.primary_action(); }
			} },
		},
	});
	page.on_page_load(wrapper);
	await Promise.resolve();
	return { ui, doc, pos, totals, cart };
}

test("the profile gates the modal button while the applied percentage stays read only", async () => {
	const { ui, doc, pos, totals, cart } = await openPOS(0);
	assert.equal(totals.button, null);
	assert.ok(ui.classes.has("rt-pos-hide-manual-discount"));
	assert.match(ui.stylesheet, /\.point-of-sale-app \.cart-totals-section \.add-discount-wrapper\s*\{\s*display:\s*none !important/);
	assert.match(ui.stylesheet, /\.rt-pos-discount-applied \.cart-totals-section \.add-discount-wrapper\s*\{[^}]*pointer-events:\s*none !important/);
	assert.match(ui.stylesheet, /\.rt-pos-hide-manual-discount \.item-details-container \.discount_percentage-control\s*\{\s*display:\s*none !important/);

	pos.settings.allow_discount_change = "1";
	ui.rerender();
	assert.equal(totals.button.textContent, "Agregar descuento");
	assert.equal(totals.button.disabled, false);
	doc.items = [];
	ui.rerender();
	assert.equal(totals.button.disabled, true);
	doc.items = [{ item_code: "A" }];
	cart.show_discount_control();
	assert.equal(ui.native_edits, undefined);

	doc.additional_discount_percentage = 12;
	ui.rerender();
	assert.equal(totals.button.textContent, "Cambiar descuento");
	assert.ok(ui.classes.has("rt-pos-discount-applied"));
	pos.settings.allow_discount_change = 0;
	ui.rerender();
	assert.equal(totals.button, null);
	assert.ok(ui.classes.has("rt-pos-discount-applied"));
	pos.settings.allow_discount_change = 1;
	doc.docstatus = 1;
	ui.rerender();
	assert.equal(totals.button, null);
});

test("the modal converts amount and percentage and applies through the POS invoice field", async () => {
	const { ui, doc, totals } = await openPOS();
	ui.handlers[".rt-pos-discount-btn"]();
	assert.equal(ui.dialog.options.fields[0].options, "NIO");
	await ui.dialog.edit("amount", 125);
	assert.equal(ui.dialog.get_value("percentage"), 12.5);
	await Promise.all([ui.dialog.apply(), ui.dialog.apply()]);
	assert.deepEqual(ui.calls.filter((call) => call[2] === "additional_discount_percentage").map((call) => call[3]), [12.5]);
	assert.equal(ui.rendered.at(-1), 12.5);
	assert.equal(ui.triggered, "calculate_taxes_and_totals");
	assert.ok(ui.classes.has("rt-pos-discount-applied"));
	assert.equal(totals.button.textContent, "Cambiar descuento");

	ui.handlers[".rt-pos-discount-btn"]();
	assert.equal(ui.dialog.get_value("amount"), 125);
	assert.equal(ui.dialog.get_value("percentage"), 12.5);
	await ui.dialog.edit("percentage", 20);
	assert.equal(ui.dialog.get_value("amount"), 200);
	await ui.dialog.apply();
	assert.deepEqual(ui.calls.filter((call) => call[2] === "additional_discount_percentage").map((call) => call[3]), [12.5, 20]);
	assert.equal(doc.discount_amount, 200);

	ui.handlers[".rt-pos-discount-btn"]();
	await ui.dialog.edit("amount", 0);
	await ui.dialog.apply();
	assert.equal(doc.additional_discount_percentage, 0);
	assert.equal(ui.rendered.at(-1), 0);
	assert.equal(ui.classes.has("rt-pos-discount-applied"), false);
});

test("the modal rejects excessive discounts and uses the original total when editing", async () => {
	const { ui } = await openPOS(1, {
		grand_total: 870, discount_amount: 100, additional_discount_percentage: 10,
	});
	ui.handlers[".rt-pos-discount-btn"]();
	await ui.dialog.edit("amount", 250);
	assert.equal(ui.dialog.get_value("percentage"), 25);
	await ui.dialog.edit("percentage", 101);
	await ui.dialog.apply();
	assert.equal(ui.calls.length, 0);
	assert.equal(ui.messages.length, 1);
	assert.equal(ui.dialog.visible, true);

	await ui.dialog.edit("amount", 1001);
	await ui.dialog.apply();
	assert.equal(ui.calls.length, 0);
	assert.equal(ui.messages.length, 2);
});

test("an amount-only discount can be cleared and net-total conversion uses its own base", async () => {
	const { ui } = await openPOS(1, {
		apply_discount_on: "Net Total", net_total: 180, grand_total: 210,
		discount_amount: 20, additional_discount_percentage: 0,
	});
	ui.handlers[".rt-pos-discount-btn"]();
	await ui.dialog.edit("amount", 50);
	assert.equal(ui.dialog.get_value("percentage"), 25);
	await ui.dialog.edit("amount", 0);
	await ui.dialog.apply();
	assert.equal(ui.calls[0][2], "discount_amount");
	assert.equal(ui.calls[0][3], 0);
});

test("the Retail Tools option permits a discount even when the POS profile disallows it", async () => {
	const { ui, doc, totals } = await openPOS(0, {}, {
		allow_discount_without_profile_permission: true,
		require_discount_password: false,
	});
	assert.equal(totals.button.textContent, "Agregar descuento");
	assert.ok(ui.classes.has("rt-pos-hide-manual-discount"));
	ui.handlers[".rt-pos-discount-btn"]();
	assert.equal(ui.dialog.options.fields.some((field) => field.fieldname === "approval_password"), false);
	await ui.dialog.edit("amount", 100);
	await ui.dialog.apply();
	assert.equal(doc.additional_discount_percentage, 10);
	assert.equal(ui.approvals.length, 0);
});

test("the approval password is required and verified before the invoice discount is changed", async () => {
	const { ui, doc } = await openPOS(0, {}, {
		allow_discount_without_profile_permission: true,
		require_discount_password: true,
	});
	ui.handlers[".rt-pos-discount-btn"]();
	assert.ok(ui.dialog.options.fields.some((field) => field.fieldname === "approval_password"));
	await ui.dialog.edit("percentage", 15);
	await ui.dialog.apply();
	assert.equal(ui.approvals.length, 0);
	assert.equal(doc.additional_discount_percentage, 0);

	await ui.dialog.edit("approval_password", "incorrecta");
	await ui.dialog.apply();
	assert.equal(doc.additional_discount_percentage, 0);
	assert.equal(ui.approvals.length, 1);
	assert.equal(ui.dialog.get_value("approval_password"), "");

	await ui.dialog.edit("approval_password", "clave segura");
	await ui.dialog.apply();
	assert.equal(ui.approvals.length, 2);
	assert.equal(JSON.parse(ui.approvals[1].snapshot).additional_discount_percentage, 15);
	assert.equal(doc.additional_discount_percentage, 15);
	assert.equal(doc.retail_tools_discount_approval, "approved-token");
	assert.equal(ui.dialog.get_value("approval_password"), "");

	ui.handlers[".rt-pos-discount-btn"]();
	await ui.dialog.edit("percentage", 0);
	await ui.dialog.apply();
	assert.equal(doc.additional_discount_percentage, 0);
	assert.equal(doc.retail_tools_discount_approval, "");
	assert.equal(ui.approvals.length, 2);
});
