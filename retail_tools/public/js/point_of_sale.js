/* global erpnext, frappe */

(() => {
	const pos_page = frappe.pages["point-of-sale"];
	if (!pos_page?.on_page_load || pos_page.on_page_load.rt_discount_field_patch) return;

	const original_on_page_load = pos_page.on_page_load;

	pos_page.on_page_load = function (wrapper) {
		const original_require = frappe.require;

		frappe.require = function (assets, callback) {
			const asset_list = Array.isArray(assets) ? assets : [assets];
			const loads_pos_bundle = asset_list.some((asset) =>
				String(asset).includes("point-of-sale.bundle.js")
			);

			if (!loads_pos_bundle || typeof callback !== "function") {
				return original_require.apply(this, arguments);
			}

			const args = Array.from(arguments);
			args[1] = function () {
				const item_details = erpnext.PointOfSale?.ItemDetails;
				const prototype = item_details?.prototype;

				if (prototype && !prototype.rt_discount_field_patch) {
					const original_get_form_fields = prototype.get_form_fields;

					prototype.get_form_fields = function (item) {
						const fields = original_get_form_fields.call(this, item);
						return this.allow_discount_change
							? fields
							: fields.filter((fieldname) => fieldname !== "discount_percentage");
					};
					prototype.rt_discount_field_patch = true;
				}

				return callback.apply(this, arguments);
			};

			return original_require.apply(this, args);
		};

		try {
			return original_on_page_load.call(this, wrapper);
		} finally {
			frappe.require = original_require;
		}
	};

	pos_page.on_page_load.rt_discount_field_patch = true;
})();
