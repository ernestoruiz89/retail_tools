const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "../retail_tools/public/js/pos_opening_entry.js"), "utf8");

test("opening the dialog uses whole seconds and saving keeps the exact previous timestamp", async () => {
	const seconds = "2026-12-03 14:34:36";
	for (const previous of [seconds + ".896000", seconds]) {
		let click, dialog, request;
		const frm = {
			doc: { name: "OPEN-1", user: "cashier", docstatus: 1, status: "Open", period_start_date: previous },
			has_perm: () => true, is_dirty: () => false, reload_doc() {},
			add_custom_button(label, handler) { click = handler; },
		};
		const frappe = {
			session: { user: "cashier" },
			ui: {
				form: { on(doctype, events) { events.refresh(frm); } },
				Dialog: class {
					constructor(options) { dialog = options; }
					show() {} hide() {} disable_primary_action() {} enable_primary_action() {}
				},
			},
			call(args) { request = args; }, show_alert() {},
		};
		vm.runInNewContext(source, { frappe, __: (s) => s });
		click();
		assert.equal(dialog.fields[0].default, seconds);
		assert.equal(request, undefined);
		await dialog.primary_action({ start: "2026-12-03 08:00:00" });
		assert.equal(request.args.previous_start, previous);
		assert.equal(request.args.new_start, "2026-12-03 08:00:00");
	}
});
