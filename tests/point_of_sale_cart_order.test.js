const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = readFileSync(path.join(__dirname, "../retail_tools/public/js/point_of_sale.js"), "utf8");

class CartNode {
	constructor(name, className) {
		this.name = name;
		this.classList = { contains: (value) => value === className };
		this.parent = null;
	}

	getAttribute(key) { return key === "data-row-name" ? this.name : null; }
	get nextElementSibling() {
		if (!this.parent) return null;
		return this.parent.children[this.parent.children.indexOf(this) + 1] || null;
	}
}

function makeCart() {
	return {
		children: [], scrollTop: 200, moves: 0,
		appendChild(node) {
			if (node.parent) node.parent.children.splice(node.parent.children.indexOf(node), 1);
			this.children.push(node);
			node.parent = this;
			this.moves++;
		},
	};
}

function addItem(cart, name) {
	cart.appendChild(new CartNode(name, "cart-item-wrapper"));
	cart.appendChild(new CartNode(null, "seperator"));
}

function visibleNames(cart) {
	return cart.children.filter((node) => node.classList.contains("cart-item-wrapper")).map((node) => node.name);
}

async function openPOS(newestFirst) {
	const cart = makeCart();
	const doc = { items: [{ name: "A" }, { name: "B" }] };
	addItem(cart, "A");
	addItem(cart, "B");
	const pos = { frm: { doc }, settings: { allow_discount_change: 0 } };
	const main = {
		querySelector: (selector) => selector === ".cart-items-section" ? cart : null,
		classList: { toggle() {} },
	};
	const wrapper = { pos, querySelector: (selector) => selector === ".layout-main-section" ? main : null };
	const page = { on_page_load() {} };
	let rerender;
	vm.runInNewContext(source, {
		__: (text) => text, $: () => ({ on() {} }),
		document: { createElement: () => ({}) },
		MutationObserver: class { constructor(callback) { rerender = callback; } observe() {} },
		frappe: {
			pages: { "point-of-sale": page }, dom: { set_style() {} },
			xcall: async () => ({ newest_cart_item_first: newestFirst }),
		},
	});
	page.on_page_load(wrapper);
	await new Promise(setImmediate);
	return { cart, doc, rerender };
}

test("newest-first setting moves the rendered item and separator to the top", async () => {
	const { cart, doc, rerender } = await openPOS(true);
	assert.deepEqual(visibleNames(cart), ["B", "A"]);
	assert.deepEqual(cart.children.map((node) => node.name || "separator"),
		["B", "separator", "A", "separator"]);
	assert.deepEqual(doc.items.map((item) => item.name), ["A", "B"]);
	assert.equal(cart.scrollTop, 0);

	const moves = cart.moves;
	rerender();
	assert.equal(cart.moves, moves);

	doc.items.push({ name: "C" });
	rerender(); // The invoice item exists, but ERPNext has not rendered its card yet.
	assert.deepEqual(visibleNames(cart), ["B", "A"]);
	addItem(cart, "C");
	cart.scrollTop = 300;
	rerender();
	assert.deepEqual(visibleNames(cart), ["C", "B", "A"]);
	assert.equal(cart.scrollTop, 0);
	assert.deepEqual(doc.items.map((item) => item.name), ["A", "B", "C"]);
});

test("disabling the setting preserves ERPNext's original cart order", async () => {
	const { cart, doc, rerender } = await openPOS(false);
	assert.deepEqual(visibleNames(cart), ["A", "B"]);
	assert.equal(cart.scrollTop, 200);
	doc.items.push({ name: "C" });
	addItem(cart, "C");
	rerender();
	assert.deepEqual(visibleNames(cart), ["A", "B", "C"]);
});
