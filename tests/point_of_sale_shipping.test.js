const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = readFileSync(path.join(__dirname, "../retail_tools/public/js/point_of_sale.js"), "utf8");

async function openPOS(items = [{ item_code: "E001", stock_uom: "Unidad" }]) {
	const ui = { buttons: [], messages: [] };
	const doc = { items: [], customer: "Cliente", docstatus: 0, currency: "NIO" };
	const header = { isConnected: true, appendChild(button) { ui.buttons.push(button); } };
	const main = {
		querySelector: (selector) => selector.startsWith(".items-selector") ? header : null,
		classList: { toggle() {} },
	};
	const frm = {
		doc,
		add_child(field, data) {
			const row = { ...data, doctype: "POS Invoice Item", name: String(doc.items.length + 1) };
			doc.items.push(row);
			return row;
		},
		async trigger() {},
	};
	const pos = {
		frm, pos_profile: "Diriamba", settings: { warehouse: "Tienda", selling_price_list: "Ventas" },
		async trigger_new_item_events(row) { Object.assign(row, { item_name: "Envío", price_list_rate: 0, rate: 0 }); },
		update_cart_html() { ui.total = doc.items.reduce((sum, row) => sum + row.qty * row.rate, 0); },
	};
	const page = { on_page_load() {} };
	vm.runInNewContext(source, {
		__: (s) => s, $: () => ({ on() {} }),
		document: { createElement: () => ({ addEventListener(event, callback) { this[event] = callback; } }) },
		MutationObserver: class { constructor(cb) { ui.rerender = cb; } observe() {} },
		frappe: {
			pages: { "point-of-sale": page }, dom: { set_style() {}, freeze() {}, unfreeze() {} },
			async xcall(method, args) {
				if (method.endsWith("get_pos_receipt_options")) return {};
				assert.equal(args.pos_profile, "Diriamba");
				assert.equal(args.search_term, "E001");
				return { items: items.slice(args.start, args.start + args.page_length) };
			},
			msgprint: (message) => ui.messages.push(message),
			ui: { Dialog: class {
				constructor(options) { Object.assign(this, options); }
				show() { ui.dialog = this; }
				hide() { ui.dialog = null; }
			} },
			model: {
				async set_value(type, name, field, value) { doc.items.find((row) => row.name === name)[field] = value; },
				clear_doc(type, name) { doc.items = doc.items.filter((row) => row.name !== name); },
			},
		},
	});
	page.on_page_load({ pos, querySelector: () => main });
	await new Promise(setImmediate);
	return { ui, pos, doc };
}

test("shipping asks for an amount before adding E001 and keeps separate shipment rates", async () => {
	const { ui, doc } = await openPOS();
	ui.rerender();
	assert.equal(ui.buttons.length, 1);
	ui.buttons[0].click();
	assert.equal(ui.dialog.fields[0].options, "NIO");
	ui.dialog.hide();
	assert.equal(doc.items.length, 0);
	ui.buttons[0].click();
	await ui.dialog.primary_action({ amount: 0 });
	assert.equal(doc.items.length, 0);
	const dialog = ui.dialog;
	await Promise.all([dialog.primary_action({ amount: 35.50 }), dialog.primary_action({ amount: 35.50 })]);
	ui.buttons[0].click();
	await ui.dialog.primary_action({ amount: 70 });
	assert.deepEqual(doc.items.map((row) => [row.item_code, row.qty, row.price_list_rate, row.rate]),
		[["E001", 1, 35.5, 35.5], ["E001", 1, 70, 70]]);
	assert.equal(ui.total, 105.5);
});

test("shipping removes a partially loaded row and permits a retry", async () => {
	const { ui, doc, pos } = await openPOS();
	const load = pos.trigger_new_item_events;
	pos.trigger_new_item_events = async () => { throw Error("load failed"); };
	ui.buttons[0].click();
	await ui.dialog.primary_action({ amount: 12 });
	assert.equal(doc.items.length, 0);
	assert.equal(ui.total, 0);
	assert.equal(ui.messages.length, 1);
	pos.trigger_new_item_events = load;
	await ui.dialog.primary_action({ amount: 12 });
	assert.equal(ui.total, 12);
});

test("shipping is only offered for an exact item in the POS catalog", async () => {
	const similar = Array.from({ length: 40 }, () => ({ item_code: "XE001" }));
	assert.equal((await openPOS(similar)).ui.buttons.length, 0);
	assert.equal((await openPOS([...similar, { item_code: "E001" }])).ui.buttons.length, 1);
});
