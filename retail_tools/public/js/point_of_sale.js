/* global frappe, __, $ */

(() => {
	const page = frappe.pages["point-of-sale"];
	const on_page_load = page?.on_page_load;
	if (!on_page_load || on_page_load.rt_discount_visibility) return;

	async function find_shipping_item(pos, shipping_code) {
		const page_length = 40;
		for (let start = 0; ; start += page_length) {
			const result = await frappe.xcall("erpnext.selling.page.point_of_sale.point_of_sale.get_items", {
				start, page_length, search_term: shipping_code, item_group: "",
				pos_profile: pos.pos_profile, price_list: pos.frm?.doc?.selling_price_list || pos.settings.selling_price_list,
			});
			const items = result?.items || [];
			const item = items.find((entry) => entry.item_code === shipping_code);
			if (item || items.length < page_length) return item;
		}
	}

	function show_shipping_dialog(pos, item) {
		const frm = pos.frm;
		const invoice = frm?.doc;
		if (!invoice || Number(invoice.docstatus) !== 0 || Number(invoice.is_return)) return;
		if (!invoice.customer) return pos.raise_customer_selection_alert();

		let adding = false;
		const dialog = new frappe.ui.Dialog({
			title: __("Agregar envío"),
			fields: [{
				fieldname: "amount", fieldtype: "Currency", reqd: 1,
				label: __("Valor del envío ({0})", [invoice.currency]),
				options: invoice.currency,
			}],
			primary_action_label: __("Agregar al carrito"),
			async primary_action({ amount }) {
				if (adding) return;
				const rate = Number(amount);
				if (!Number.isFinite(rate) || rate <= 0) {
					frappe.msgprint(__("Ingrese un valor de envío mayor que cero."));
					return;
				}
				if (pos.frm?.doc !== invoice || Number(invoice.docstatus) !== 0 || Number(invoice.is_return)) {
					dialog.hide();
					return;
				}
				adding = true;
				frappe.dom.freeze();
				let row;
				try {
					row = frm.add_child("items", {
						item_code: item.item_code, qty: 1, warehouse: pos.settings.warehouse,
						uom: item.uom || item.stock_uom, stock_uom: item.stock_uom, use_serial_batch_fields: 1,
					});
					await pos.trigger_new_item_events(row);
					if (!invoice.items.includes(row) || !row.item_name) {
						throw new Error("Missing POS item details");
					}
					if (Number(item.is_stock_item) && !pos.allow_negative_stock) {
						await pos.check_stock_availability(row, row.conversion_factor, row.warehouse);
					}
					// Item defaults can return a zero rate when there is no Item Price.
					await frappe.model.set_value(row.doctype, row.name, "price_list_rate", rate);
					await frappe.model.set_value(row.doctype, row.name, "rate", rate);
					pos.update_cart_html(row);
					dialog.hide();
				} catch (error) {
					if (row) {
						if (invoice.items.includes(row)) frappe.model.clear_doc(row.doctype, row.name);
						await frm.trigger("calculate_taxes_and_totals");
						pos.update_cart_html(row, true);
					}
					if (!error?._server_messages) frappe.msgprint(__("No se pudo agregar el envío. Revise los avisos del POS e inténtelo de nuevo."));
				} finally {
					adding = false;
					frappe.dom.unfreeze();
				}
			},
		});
		dialog.show();
	}

	function get_discount_basis(doc) {
		const total_field = doc.apply_discount_on === "Net Total" ? "net_total" : "grand_total";
		const amount = Number(doc.discount_amount) || 0;
		const percentage = Number(doc.additional_discount_percentage) || 0;
		if (amount > 0 && percentage > 0) return amount * 100 / percentage;
		return (Number(doc[total_field]) || 0) + amount;
	}

	function discount_snapshot(invoice, percentage) {
		return {
			doctype: invoice.doctype,
			company: invoice.company,
			pos_profile: invoice.pos_profile,
			customer: invoice.customer,
			currency: invoice.currency,
			apply_discount_on: invoice.apply_discount_on,
			additional_discount_percentage: percentage,
			items: invoice.items.map((item) => ({
				item_code: item.item_code, uom: item.uom, qty: item.qty,
				rate: item.rate, discount_percentage: item.discount_percentage,
			})),
		};
	}

	function show_discount_dialog(pos, pos_options, on_applied) {
		const frm = pos?.frm;
		const invoice = frm?.doc;
		const allowed = Number(pos?.settings?.allow_discount_change) === 1 ||
			pos_options.allow_discount_without_profile_permission;
		if (!pos_options.loaded || !allowed ||
			!invoice || Number(invoice.docstatus) !== 0 || Number(invoice.is_return) || !invoice.items?.length) return;
		if (!["Net Total", "Grand Total"].includes(invoice.apply_discount_on)) {
			frappe.msgprint(__("Configure dónde se aplica el descuento en el perfil POS."));
			return;
		}
		const basis = get_discount_basis(invoice);
		if (!Number.isFinite(basis) || basis <= 0) {
			frappe.msgprint(__("Agregue productos con un total mayor que cero antes de aplicar un descuento."));
			return;
		}

		let dialog;
		let syncing = false;
		let applying = false;
		let last_edited = "percentage";
		let pending_sync = Promise.resolve();
		const initial_amount = Number(invoice.discount_amount) || 0;
		const initial_percentage = Number(invoice.additional_discount_percentage) ||
			(initial_amount ? initial_amount * 100 / basis : 0);
		const sync_fields = (source, value) => {
			if (!dialog || syncing) return;
			last_edited = source;
			const number = Number(value);
			if (!Number.isFinite(number)) return;
			const other_field = source === "amount" ? "percentage" : "amount";
			const converted = source === "amount" ? number * 100 / basis : basis * number / 100;
			syncing = true;
			pending_sync = Promise.resolve(dialog.set_value(other_field, converted))
				.finally(() => { syncing = false; });
			return pending_sync;
		};
		dialog = new frappe.ui.Dialog({
			title: __("Descuento de la venta"),
			fields: [
				{
					fieldname: "amount", fieldtype: "Currency", options: invoice.currency,
					label: __("Importe"), default: initial_amount,
					onchange() { return sync_fields("amount", this.get_value()); },
				},
				{
					fieldname: "percentage", fieldtype: "Float", precision: 8,
					label: __("Porcentaje"), default: initial_percentage,
					onchange() { return sync_fields("percentage", this.get_value()); },
				},
				...(pos_options.require_discount_password ? [{
					fieldname: "approval_password", fieldtype: "Password",
					label: __("Contraseña para aprobar el descuento"),
				}] : []),
			],
			primary_action_label: __("Aplicar descuento"),
			async primary_action() {
				if (applying) return;
				await pending_sync;
				if (applying) return;
				if (pos.frm?.doc !== invoice || Number(invoice.docstatus) !== 0 || Number(invoice.is_return)) {
					dialog.hide();
					return;
				}
				const amount = Number(dialog.get_value("amount"));
				const entered_percentage = Number(dialog.get_value("percentage"));
				const percentage = last_edited === "amount" ? amount * 100 / basis : entered_percentage;
				if (!Number.isFinite(amount) || !Number.isFinite(percentage) ||
					amount < 0 || amount > basis || percentage < 0 || percentage > 100) {
					frappe.msgprint(__("El descuento debe estar entre cero y el total de la venta (0 % a 100 %)."));
					return;
				}
				applying = true;
				try {
					const snapshot = JSON.stringify(discount_snapshot(invoice, percentage));
					let approval = "";
					if (pos_options.require_discount_password && percentage > 0) {
						const password = dialog.get_value("approval_password");
						if (!password) {
							frappe.msgprint(__("Ingrese la contraseña para aprobar el descuento."));
							return;
						}
						try {
							approval = await frappe.xcall("retail_tools.utils.pos_discount.approve_pos_discount", {
								password, snapshot,
							});
						} finally {
							await dialog.set_value("approval_password", "");
						}
					}
					if (pos.frm?.doc !== invoice || Number(invoice.docstatus) !== 0 ||
						JSON.stringify(discount_snapshot(invoice, percentage)) !== snapshot) {
						frappe.msgprint(__("La factura cambió. Abra nuevamente el descuento para aplicarlo."));
						return;
					}
					const field = percentage === 0 && !Number(invoice.additional_discount_percentage)
						? "discount_amount" : "additional_discount_percentage";
					await frappe.model.set_value(invoice.doctype, invoice.name, field, percentage);
					await frm.trigger("calculate_taxes_and_totals");
					await frappe.model.set_value(
						invoice.doctype, invoice.name, "retail_tools_discount_approval", approval
					);
					pos.cart?.hide_discount_control(Number(invoice.additional_discount_percentage) || 0);
					pos.cart?.update_totals_section(frm);
					on_applied();
					dialog.hide();
				} catch (error) {
					if (!error?._server_messages) {
						frappe.msgprint(__("No se pudo aplicar el descuento. Inténtelo de nuevo."));
					}
				} finally {
					applying = false;
				}
			},
		});
		dialog.show();
	}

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
		.rt-pos-hide-manual-discount .item-details-container .discount_percentage-control {
			display: none !important;
		}
		.rt-pos-hide-manual-discount .numpad-section [data-button-value="discount_percentage"] {
			visibility: hidden;
		}
		.point-of-sale-app .cart-totals-section .add-discount-wrapper {
			display: none !important;
		}
		.rt-pos-discount-applied .cart-totals-section .add-discount-wrapper {
			display: flex !important;
			pointer-events: none !important;
			cursor: default;
		}
		.point-of-sale-app .cart-totals-section .rt-pos-discount-btn {
			width: 100%;
			margin-bottom: 8px;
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
		.rt-pos-show-item-codes .point-of-sale-app .items-selector .items-container.show-item-image .item-wrapper .item-detail {
			height: auto;
			min-height: 4.5rem;
			padding-top: var(--padding-xs);
			padding-bottom: var(--padding-xs);
		}
		.rt-pos-show-item-codes .point-of-sale-app .items-selector .item-wrapper .rt-pos-item-code {
			font-size: var(--text-sm);
			color: var(--gray-600);
			line-height: 1.2;
		}
	`, "rt-pos-manual-discount");

	page.on_page_load = function (wrapper) {
		const result = on_page_load.apply(this, arguments);
		const main = wrapper.querySelector(".layout-main-section");
		if (main) {
			let shipping_header;
			const sync_shipping_button = () => {
				const pos = wrapper.pos;
				const header = main.querySelector(".items-selector .filter-section .label");
				if (!pos_options.loaded || !pos_options.show_shipping_button || !pos_options.shipping_item ||
					!header || header === shipping_header || !pos?.pos_profile || !pos.settings) return;
				shipping_header = header;
				const shipping_code = pos_options.shipping_item;
				find_shipping_item(pos, shipping_code).then((item) => {
					if (!item || !header.isConnected || wrapper.pos !== pos ||
						!pos_options.show_shipping_button || pos_options.shipping_item !== shipping_code) return;
					const button = document.createElement("button");
					button.type = "button";
					button.className = "btn btn-default btn-sm ml-2 rt-pos-shipping-btn";
					button.textContent = __("Agregar envío");
					button.addEventListener("click", () => show_shipping_dialog(pos, item));
					header.appendChild(button);
				}).catch(() => {
					// Retry catalog lookup when the cashier reopens the POS.
				});
			};
			const pos_options = {
				loaded: false, hide_email_receipt: false, enable_whatsapp_link: false,
				show_shipping_button: false, shipping_item: "",
				newest_cart_item_first: false, show_item_codes: false,
				allow_discount_without_profile_permission: false, require_discount_password: false,
			};
			const sync_cart_order = () => {
				if (!pos_options.loaded || !pos_options.newest_cart_item_first) return;
				const items = wrapper.pos?.frm?.doc?.items;
				const cart = main.querySelector(".cart-items-section");
				if (!cart || !items || items.length < 2) return;
				const rendered = Array.from(cart.children).filter((node) => node.classList.contains("cart-item-wrapper"));
				if (rendered.length !== items.length) return;
				const by_name = new Map(rendered.map((node) => [node.getAttribute("data-row-name"), node]));
				const newest_first = items.map((item) => by_name.get(item.name)).reverse();
				if (newest_first.some((node) => !node) ||
					newest_first.every((node, index) => node === rendered[index])) return;
				// ERPNext renders a .seperator sibling after each cart item.
				const pairs = newest_first.map((node) => ({ node, separator: node.nextElementSibling }));
				if (pairs.some(({ separator }) => !separator?.classList.contains("seperator"))) return;
				for (const { node, separator } of pairs) {
					cart.appendChild(node);
					cart.appendChild(separator);
				}
				cart.scrollTop = 0;
			};
			const sync_cart_item_codes = () => {
				if (!pos_options.loaded || !pos_options.show_item_codes) return;
				const items = wrapper.pos?.frm?.doc?.items;
				const cart = main.querySelector(".cart-items-section");
				if (!cart || !items?.length) return;
				const by_name = new Map(items.map((item) => [item.name, item.item_code]));
				for (const row of cart.querySelectorAll(".cart-item-wrapper")) {
					const code = by_name.get(row.getAttribute("data-row-name"));
					const details = row.querySelector(".item-name-desc");
					if (!code || !details) continue;
					let description = details.querySelector(".item-desc");
					if (!description) {
						description = document.createElement("div");
						description.className = "item-desc";
						details.appendChild(description);
					}
					if (description.textContent !== code) description.textContent = code;
				}
			};
			const sync_item_card_codes = () => {
				if (!pos_options.loaded || !pos_options.show_item_codes) return;
				const catalog = main.querySelector(".items-selector .items-container.show-item-image");
				if (!catalog) return;
				for (const card of catalog.querySelectorAll(".item-wrapper")) {
					const code = card.getAttribute("data-item-code");
					const details = card.querySelector(".item-detail");
					const name = details?.querySelector(".item-name");
					if (!code || !name) continue;
					let code_line = details.querySelector(".rt-pos-item-code");
					if (!code_line) {
						code_line = document.createElement("div");
						code_line.className = "rt-pos-item-code";
						name.after(code_line);
					}
					if (code_line.textContent !== code) code_line.textContent = code;
				}
			};
			const sync_discount_visibility = () => {
				main.classList.toggle(
					"rt-pos-hide-manual-discount",
					Number(wrapper.pos?.settings?.allow_discount_change) !== 1
				);
			};
			const sync_discount_button = () => {
				const pos = wrapper.pos;
				const invoice = pos?.frm?.doc;
				const totals = main.querySelector(".cart-totals-section");
				if (!totals) return;
				if (pos?.cart?.show_discount_control && !pos.cart.rt_modal_discount_only) {
					pos.cart.show_discount_control = () => {};
					pos.cart.rt_modal_discount_only = true;
				}
				const applied = Number(invoice?.additional_discount_percentage) > 0;
				main.classList.toggle("rt-pos-discount-applied", applied);
				const native_control = totals.querySelector(".add-discount-wrapper");
				let button = totals.querySelector(".rt-pos-discount-btn");
				const allowed = pos_options.loaded &&
					(Number(pos?.settings?.allow_discount_change) === 1 ||
						pos_options.allow_discount_without_profile_permission) &&
					invoice && Number(invoice.docstatus) === 0 && !Number(invoice.is_return);
				if (!allowed) {
					button?.remove();
					return;
				}
				if (!button) {
					button = document.createElement("button");
					button.type = "button";
					button.className = "btn btn-default rt-pos-discount-btn";
					totals.insertBefore(button, native_control);
				}
				button.disabled = !invoice.items?.length;
				const label = applied ? __("Cambiar descuento") : __("Agregar descuento");
				if (button.textContent !== label) button.textContent = label;
			};
			const sync_email_visibility = () => {
				main.classList.toggle("rt-pos-hide-email-receipt", pos_options.hide_email_receipt);
			};
			const sync_whatsapp_button = () => {
				const buttons = main.querySelector(".past-order-summary .summary-btns");
				if (!buttons) return;
				const doc = wrapper.pos?.order_summary?.doc;
				const can_share =
					pos_options.enable_whatsapp_link &&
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
				sync_shipping_button();
				sync_cart_order();
				sync_cart_item_codes();
				sync_item_card_codes();
				sync_discount_visibility();
				sync_discount_button();
				sync_whatsapp_button();
			}).observe(main, { childList: true, subtree: true });
			$(main).on("click", ".rt-pos-discount-btn", () => {
				show_discount_dialog(wrapper.pos, pos_options, sync_discount_button);
			});
			$(main).on("click", ".rt-whatsapp-btn", () => {
				if (!pos_options.enable_whatsapp_link) return;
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
					pos_options.hide_email_receipt = Boolean(settings.hide_email_receipt);
					pos_options.enable_whatsapp_link = Boolean(settings.enable_whatsapp_link);
					pos_options.show_shipping_button = Boolean(settings.show_shipping_button);
					pos_options.shipping_item = settings.shipping_item || "";
					pos_options.newest_cart_item_first = Boolean(settings.newest_cart_item_first);
					pos_options.show_item_codes = Boolean(settings.show_item_codes);
					main.classList.toggle("rt-pos-show-item-codes", pos_options.show_item_codes);
					pos_options.allow_discount_without_profile_permission =
						Boolean(settings.allow_discount_without_profile_permission);
					pos_options.require_discount_password = Boolean(settings.require_discount_password);
					pos_options.loaded = true;
					sync_shipping_button();
					sync_cart_order();
					sync_cart_item_codes();
					sync_item_card_codes();
					sync_discount_button();
					sync_email_visibility();
					sync_whatsapp_button();
				})
				.catch(() => {
					// Keep the email button visible and WhatsApp hidden if settings cannot be read.
				});
			sync_shipping_button();
			sync_cart_item_codes();
			sync_item_card_codes();
			sync_discount_visibility();
			sync_discount_button();
			sync_email_visibility();
			sync_whatsapp_button();
		}
		return result;
	};
	page.on_page_load.rt_discount_visibility = true;
})();
