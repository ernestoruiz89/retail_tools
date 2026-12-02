const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = readFileSync(path.join(__dirname, "../retail_tools/public/js/point_of_sale.js"), "utf8");

class CartNode {
	constructor(name, className, description = "Pulsera CM") {
		this.name = name;
		this.classList = { contains: (value) => value === className };
		this.parent = null;
		if (className === "cart-item-wrapper") {
			this.details = {
				description: description === null ? null : { textContent: description },
				querySelector(selector) { return selector === ".item-desc" ? this.description : null; },
				appendChild(node) { this.description = node; },
			};
		}
	}

	getAttribute(key) { return key === "data-row-name" ? this.name : null; }
	querySelector(selector) { return selector === ".item-name-desc" ? this.details : null; }
	get nextElementSibling() {
		if (!this.parent) return null;
		return this.parent.children[this.parent.children.indexOf(this) + 1] || null;
	}
}

function makeCart() {
	return {
		children: [], scrollTop: 200, moves: 0,
		querySelectorAll(selector) {
			return selector === ".cart-item-wrapper" ?
				this.children.filter((node) => node.classList.contains("cart-item-wrapper")) : [];
		},
		appendChild(node) {
			if (node.parent) node.parent.children.splice(node.parent.children.indexOf(node), 1);
			this.children.push(node);
			node.parent = this;
			this.moves++;
		},
	};
}

function addItem(cart, name, description = "Pulsera CM") {
	cart.appendChild(new CartNode(name, "cart-item-wrapper", description));
	cart.appendChild(new CartNode(null, "seperator"));
}

function makeCard(code, hiddenList = false) {
	const classes = new Set();
	const details = {
		codeLine: null, inserts: 0,
		name: {
			parentElement: null,
			after(node) { details.codeLine = node; details.inserts++; },
		},
		querySelector(selector) {
			return selector === ".item-name" ? this.name :
				selector === ".rt-pos-item-code" ? this.codeLine : null;
		},
	};
	details.name.parentElement = details;
	const card = {
		details,
		classList: { add(value) { classes.add(value); }, contains(value) { return classes.has(value); } },
		getAttribute(key) { return key === "data-item-code" ? code : null; },
		closest(selector) { return selector === ".hide-item-image" && hiddenList ? this : null; },
	};
	details.name.closest = (selector) => selector === "[data-item-code]" ? card : null;
	return card;
}

function visibleNames(cart) {
	return cart.children.filter((node) => node.classList.contains("cart-item-wrapper")).map((node) => node.name);
}

async function openPOS(newestFirst, showCodes = false) {
	const cart = makeCart();
	const doc = { items: [
		{ name: "A", item_code: "74300013", description: "Pulsera CM" },
		{ name: "B", item_code: "74300014", description: "Pulsera CM" },
	] };
	addItem(cart, "A");
	addItem(cart, "B", null);
	const catalog = {
		cards: [makeCard("74300013"), makeCard("74300014")],
	};
	const pos = { frm: { doc }, settings: { allow_discount_change: 0 } };
	const main = {
		querySelector: (selector) => selector === ".cart-items-section" ? cart : null,
		querySelectorAll: (selector) => selector === ".items-selector .item-name" ?
			catalog.cards.map((card) => card.details.name) : [],
		classList: { toggle() {} },
	};
	const wrapper = { pos, querySelector: (selector) => selector === ".layout-main-section" ? main : null };
	const page = { on_page_load() {} };
	let rerender;
	vm.runInNewContext(source, {
		__: (text) => text, $: () => ({ on() {} }),
		document: { createElement: () => ({ textContent: "" }) },
		MutationObserver: class { constructor(callback) { rerender = callback; } observe() {} },
		frappe: {
			pages: { "point-of-sale": page }, dom: { set_style() {} },
			xcall: async () => ({ newest_cart_item_first: newestFirst, show_item_codes: showCodes }),
		},
	});
	page.on_page_load(wrapper);
	await new Promise(setImmediate);
	return { cart, catalog, doc, rerender };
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
	const { cart, catalog, doc, rerender } = await openPOS(false);
	assert.deepEqual(visibleNames(cart), ["A", "B"]);
	assert.equal(cart.scrollTop, 200);
	assert.equal(cart.children[0].details.description.textContent, "Pulsera CM");
	assert.equal(catalog.cards[0].details.codeLine, null);
	doc.items.push({ name: "C" });
	addItem(cart, "C");
	rerender();
	assert.deepEqual(visibleNames(cart), ["A", "B", "C"]);
});

test("item codes appear in the cart and cards without an items-container wrapper", async () => {
	const { cart, catalog, doc, rerender } = await openPOS(false, true);
	assert.equal(cart.children[0].details.description.textContent, "74300013");
	assert.equal(cart.children[2].details.description.textContent, "74300014");
	assert.equal(catalog.cards[0].details.codeLine.textContent, "74300013");
	assert.equal(catalog.cards[0].details.codeLine.className, "rt-pos-item-code");
	assert.equal(catalog.cards[0].classList.contains("rt-pos-has-item-code"), true);
	assert.equal(catalog.cards[0].details.inserts, 1);
	assert.equal(doc.items[0].description, "Pulsera CM");

	// Native ERPNext can redraw a cart row or replace the catalog during a search.
	cart.children[0].details.description.textContent = "Pulsera CM";
	catalog.cards.push(makeCard("74300015"));
	catalog.cards.push(makeCard("74300016", true));
	rerender();
	assert.equal(cart.children[0].details.description.textContent, "74300013");
	assert.equal(catalog.cards[2].details.codeLine.textContent, "74300015");
	assert.equal(catalog.cards[3].details.codeLine, null);
	rerender();
	assert.equal(catalog.cards[0].details.inserts, 1);

	// The site's wholesale Client Script replaces the cards when it renders search results.
	catalog.cards = [makeCard("74300013"), makeCard("74300017")];
	rerender();
	assert.equal(catalog.cards[0].details.codeLine.textContent, "74300013");
	assert.equal(catalog.cards[1].details.codeLine.textContent, "74300017");
});
