/* global frappe */

(() => {
	const page = frappe.pages["point-of-sale"];
	const on_page_load = page?.on_page_load;
	if (!on_page_load || on_page_load.rt_discount_visibility) return;

	frappe.dom.set_style(`
		.rt-pos-hide-manual-discount .cart-totals-section .add-discount-wrapper,
		.rt-pos-hide-manual-discount .item-details-container .discount_percentage-control {
			display: none !important;
		}
		.rt-pos-hide-manual-discount .numpad-section [data-button-value="discount_percentage"] {
			visibility: hidden;
		}
	`, "rt-pos-manual-discount");

	page.on_page_load = function (wrapper) {
		const result = on_page_load.apply(this, arguments);
		const main = wrapper.querySelector(".layout-main-section");
		if (main) {
			const sync_discount_visibility = () => {
				main.classList.toggle(
					"rt-pos-hide-manual-discount",
					Number(wrapper.pos?.settings?.allow_discount_change) !== 1
				);
			};
			// ERPNext mounts a new POS after loading the active profile, including on register changes.
			new MutationObserver(sync_discount_visibility).observe(main, { childList: true });
			sync_discount_visibility();
		}
		return result;
	};
	page.on_page_load.rt_discount_visibility = true;
})();
