/* global frappe, __, $ */

(() => {
	const page = frappe.pages["point-of-sale"];
	const on_page_load = page?.on_page_load;
	if (!on_page_load || on_page_load.rt_discount_visibility) return;

	function show_whatsapp_dialog(share) {
		const escaped_name = frappe.utils.escape_html(share.invoice_name);
		const escaped_invoice_url = frappe.utils.escape_html(share.invoice_url);
		const dialog = new frappe.ui.Dialog({
			title: __("Enviar factura por WhatsApp"),
			fields: [
				{
					fieldname: "phone",
					fieldtype: "Data",
					label: __("Número con código de país (opcional)"),
					default: share.phone || "",
					description: __("Si se deja vacío, WhatsApp permitirá elegir el contacto."),
				},
				{
					fieldname: "share_links",
					fieldtype: "HTML",
					options: `<p>${__("El mensaje incluirá el enlace de la factura.")}</p>
						<p><strong>${escaped_name}</strong><br>
						<a href="${escaped_invoice_url}" target="_blank" rel="noopener noreferrer">${__("Ver factura")}</a></p>`,
				},
			],
			primary_action_label: __("Abrir WhatsApp"),
			primary_action(values) {
				const phone = (values.phone || "").trim();
				const digits = phone.replace(/\D/g, "");
				if (phone && (!/^\+?[\d\s().-]+$/.test(phone) || !/^[1-9]\d{7,14}$/.test(digits))) {
					frappe.msgprint(__("Ingrese un número internacional válido, con código de país y sin ceros iniciales."));
					return;
				}

				const url = `https://wa.me/${digits}?text=${encodeURIComponent(share.invoice_url)}`;
				window.open(url, "_blank", "noopener,noreferrer");
				dialog.hide();
			},
		});
		dialog.show();
	}

	frappe.dom.set_style(`
		.rt-pos-hide-manual-discount .cart-totals-section .add-discount-wrapper,
		.rt-pos-hide-manual-discount .item-details-container .discount_percentage-control {
			display: none !important;
		}
		.rt-pos-hide-manual-discount .numpad-section [data-button-value="discount_percentage"] {
			visibility: hidden;
		}
		.rt-pos-hide-email-receipt .past-order-summary .summary-btns .email-btn {
			display: none !important;
		}
		.point-of-sale-app .past-order-summary .invoice-summary-wrapper {
			overflow: hidden;
		}
		.point-of-sale-app .past-order-summary .invoice-summary-wrapper .abs-container {
			overflow-y: auto;
			overflow-x: hidden;
		}
		.point-of-sale-app .past-order-summary .invoice-summary-wrapper .abs-container .items-container {
			min-height: 0;
			flex: 0 1 auto;
			overflow-y: auto;
		}
		.point-of-sale-app .past-order-summary .invoice-summary-wrapper .abs-container > :not(.items-container) {
			flex-shrink: 0;
		}
		.past-order-summary .summary-btns.rt-whatsapp-enabled {
			flex-wrap: wrap;
			gap: 8px;
		}
		.past-order-summary .summary-btns.rt-whatsapp-enabled > .summary-btn {
			flex: 1 1 auto !important;
			margin: 0 !important;
			white-space: nowrap;
			font-size: var(--text-md);
		}
		.past-order-summary .summary-btns .rt-whatsapp-btn {
			background-color: #25d366;
			color: #fff;
			font-weight: 600;
		}
	`, "rt-pos-manual-discount");

	page.on_page_load = function (wrapper) {
		const result = on_page_load.apply(this, arguments);
		const main = wrapper.querySelector(".layout-main-section");
		if (main) {
			const receipt_options = { hide_email_receipt: false, enable_whatsapp_link: false };
			const sync_discount_visibility = () => {
				main.classList.toggle(
					"rt-pos-hide-manual-discount",
					Number(wrapper.pos?.settings?.allow_discount_change) !== 1
				);
			};
			const sync_email_visibility = () => {
				main.classList.toggle("rt-pos-hide-email-receipt", receipt_options.hide_email_receipt);
			};
			const sync_whatsapp_button = () => {
				const buttons = main.querySelector(".past-order-summary .summary-btns");
				if (!buttons) return;
				const doc = wrapper.pos?.order_summary?.doc;
				const can_share =
					receipt_options.enable_whatsapp_link &&
					doc?.doctype === "POS Invoice" &&
					Number(doc.docstatus) === 1 &&
					buttons.children.length > 0;
				const button = buttons.querySelector(".rt-whatsapp-btn");
				if (!can_share) {
					button?.remove();
					buttons.classList.remove("rt-whatsapp-enabled");
					return;
				}
				if (!button) {
					const share_button = document.createElement("button");
					share_button.type = "button";
					share_button.className = "summary-btn btn btn-default rt-whatsapp-btn";
					share_button.textContent = __("WhatsApp");
					share_button.title = __("Enviar factura por WhatsApp");
					buttons.appendChild(share_button);
				}
				buttons.classList.add("rt-whatsapp-enabled");
			};
			// ERPNext mounts a new POS after loading the active profile, including on register changes.
			new MutationObserver(() => {
				sync_discount_visibility();
				sync_whatsapp_button();
			}).observe(main, { childList: true, subtree: true });
			$(main).on("click", ".rt-whatsapp-btn", () => {
				if (!receipt_options.enable_whatsapp_link) return;
				const invoice_name = wrapper.pos?.order_summary?.doc?.name;
				if (!invoice_name) return;
				frappe.call({
					method: "retail_tools.utils.pos_invoice_share.get_pos_invoice_share",
					args: { invoice_name },
					freeze: true,
					freeze_message: __("Preparando enlaces de la factura..."),
					callback(r) {
						if (r.message) show_whatsapp_dialog(r.message);
					},
				});
			});
			frappe.xcall("retail_tools.utils.pos_invoice_share.get_pos_receipt_options")
				.then((settings) => {
					receipt_options.hide_email_receipt = Boolean(settings.hide_email_receipt);
					receipt_options.enable_whatsapp_link = Boolean(settings.enable_whatsapp_link);
					sync_email_visibility();
					sync_whatsapp_button();
				})
				.catch(() => {
					// Keep the email button visible and WhatsApp hidden if settings cannot be read.
				});
			sync_discount_visibility();
			sync_email_visibility();
			sync_whatsapp_button();
		}
		return result;
	};
	page.on_page_load.rt_discount_visibility = true;
})();
