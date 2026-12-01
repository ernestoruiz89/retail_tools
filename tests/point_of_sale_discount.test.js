const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

test("the active POS profile controls the order discount after each register is mounted", () => {
	const page = { on_page_load() {} };
	let updateOnMount;
	let stylesheet;
	const classes = new Set();
	const main = {
		querySelector() { return null; },
		classList: {
			toggle(name, enabled) {
				if (enabled) classes.add(name);
				else classes.delete(name);
			},
		},
	};
	const wrapper = { querySelector: (selector) => selector === ".layout-main-section" ? main : null };
	const source = readFileSync(path.join(__dirname, "../retail_tools/public/js/point_of_sale.js"), "utf8");

	vm.runInNewContext(source, {
		$: () => ({ on() {} }),
		frappe: {
			xcall: async () => ({}),
			pages: { "point-of-sale": page },
			dom: { set_style(css) { stylesheet = css; } },
		},
		MutationObserver: class {
			constructor(callback) { this.callback = callback; }
			observe(target, options) {
				assert.equal(target, main);
				assert.equal(options.childList, true);
				updateOnMount = this.callback;
			}
		},
	});
	page.on_page_load(wrapper);

	// A nonempty cart sets display:flex inline, even when the register disallows discounts.
	const rule = stylesheet.match(/\.([\w-]+) \.cart-totals-section \.add-discount-wrapper[^{]*\{([^}]+)\}/);
	assert.ok(rule, "the rule must target the whole order discount control");
	const [, hiddenClass, declarations] = rule;
	assert.match(declarations, /display:\s*none\s*!important/);
	assert.ok(classes.has(hiddenClass));

	for (const allow of [0, 1, "0", "1", false]) {
		wrapper.pos = { settings: { allow_discount_change: allow } };
		updateOnMount();
		assert.equal(classes.has(hiddenClass), [0, "0", false].includes(allow));
	}
});
