import asyncio
from datetime import date, timedelta
from tkinter import messagebox, ttk
import customtkinter as ctk

from config import PAYMENT_METHODS, ROLE_PERMISSIONS
from database import queries
from services import inventory_service, sales_service
from ui import populate_tree


class OperationsTab:
    """Вкладка оформлення та перегляду продажів і прибуткових накладних."""

    def __init__(self, parent, pool, user, set_status):
        self.parent = parent
        self.pool = pool
        self.user = user
        self.set_status = set_status
        self.perms = ROLE_PERMISSIONS.get(user["role"], set())
        self.cart = []

    def show_sales(self):
        asyncio.create_task(self._render_sales_view())

    def show_invoices(self):
        asyncio.create_task(self._render_invoices_view())

    def _clear_parent(self):
        for w in self.parent.winfo_children():
            w.destroy()

    # ------------------------------------------------------------------
    # Продажі (чеки)
    # ------------------------------------------------------------------

    async def _render_sales_view(self):
        self._clear_parent()
        self.cart = []
        products = await queries.get_all_products(self.pool, stock_state="in_stock")
        self.prod_map = {
            f"{p['sku']} — {p['name']} (зал: {p['stock_qty']} {p['unit']}, {p['retail_price']} грн)": p
            for p in products
        }

        # Блок оформлення нового чека
        pos_frame = ctk.CTkFrame(self.parent)
        pos_frame.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(
            pos_frame, text="Оформлення нового чека продажу", font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=12, pady=(8, 6))

        row1 = ctk.CTkFrame(pos_frame, fg_color="transparent")
        row1.pack(fill="x", padx=12, pady=4)

        prod_labels = list(self.prod_map.keys()) or ["Немає товарів у наявності"]
        self.sale_prod_var = ctk.StringVar(value=prod_labels[0])
        ctk.CTkOptionMenu(row1, values=prod_labels, variable=self.sale_prod_var, width=440).pack(side="left", padx=(0, 8))

        self.sale_qty_e = ctk.CTkEntry(row1, placeholder_text="Кількість", width=100)
        self.sale_qty_e.insert(0, "1")
        self.sale_qty_e.pack(side="left", padx=(0, 8))

        ctk.CTkButton(row1, text="+ Додати в чек", width=130, command=self._add_to_sale_cart).pack(side="left")

        self.cart_label = ctk.CTkLabel(pos_frame, text="Кошик порожній | Разом: 0.00 грн", anchor="w")
        self.cart_label.pack(fill="x", padx=12, pady=4)

        row2 = ctk.CTkFrame(pos_frame, fg_color="transparent")
        row2.pack(fill="x", padx=12, pady=(2, 10))

        self.pay_var = ctk.StringVar(value=PAYMENT_METHODS[0])
        ctk.CTkOptionMenu(row2, values=list(PAYMENT_METHODS), variable=self.pay_var, width=210).pack(side="left", padx=(0, 10))
        ctk.CTkButton(row2, text="Провести продаж", width=160, fg_color="#2d6a4f", hover_color="#1b4332", command=lambda: asyncio.create_task(self._submit_sale())).pack(side="left", padx=(0, 8))
        ctk.CTkButton(row2, text="Очистити чек", width=120, fg_color="gray40", command=self._clear_cart).pack(side="left")

        # Журнал продажів доступний адміністратору
        if "sales_view" in self.perms:
            flt = ctk.CTkFrame(self.parent, fg_color="transparent")
            flt.pack(fill="x", padx=10, pady=(2, 6))

            self.s_from = ctk.CTkEntry(flt, placeholder_text="Дата з (YYYY-MM-DD)", width=130)
            self.s_from.insert(0, str(date.today() - timedelta(days=30)))
            self.s_from.pack(side="left", padx=(0, 6))

            self.s_to = ctk.CTkEntry(flt, placeholder_text="Дата по (YYYY-MM-DD)", width=130)
            self.s_to.insert(0, str(date.today()))
            self.s_to.pack(side="left", padx=(0, 6))

            self.s_pay_var = ctk.StringVar(value="Усі способи оплати")
            ctk.CTkOptionMenu(flt, values=["Усі способи оплати", *PAYMENT_METHODS], variable=self.s_pay_var, width=190).pack(side="left", padx=(0, 6))
            ctk.CTkButton(flt, text="Фільтрувати", width=110, command=lambda: asyncio.create_task(self._load_sales())).pack(side="left", padx=(0, 6))
            ctk.CTkButton(flt, text="Деталі чека", width=110, command=self._show_selected_sale_items).pack(side="right")

            tbl = ctk.CTkFrame(self.parent)
            tbl.pack(fill="both", expand=True, padx=10, pady=(0, 10))
            self.tree = ttk.Treeview(tbl, selectmode="browse")
            self.tree.pack(side="left", fill="both", expand=True)
            sb = ttk.Scrollbar(tbl, orient="vertical", command=self.tree.yview)
            sb.pack(side="right", fill="y")
            self.tree.configure(yscrollcommand=sb.set)
            await self._load_sales()

    def _add_to_sale_cart(self):
        prod = self.prod_map.get(self.sale_prod_var.get())
        if not prod:
            return
        try:
            qty = float(self.sale_qty_e.get())
            if qty <= 0:
                raise ValueError
        except ValueError:
            self.set_status("Вкажіть коректну кількість (> 0).", is_error=True)
            return

        self.cart.append({
            "product_id": prod["product_id"],
            "name": prod["name"],
            "quantity": qty,
            "sale_price": float(prod["retail_price"]),
        })
        self._refresh_cart_label()

    def _clear_cart(self):
        self.cart.clear()
        self._refresh_cart_label()

    def _refresh_cart_label(self):
        if not self.cart:
            self.cart_label.configure(text="Кошик порожній | Разом: 0.00 грн")
            return
        total = sum(i["quantity"] * i["sale_price"] for i in self.cart)
        summary = ", ".join(f"{i['name']} × {i['quantity']:g}" for i in self.cart)
        self.cart_label.configure(text=f"Позиції ({len(self.cart)}): {summary} | Разом: {total:.2f} грн")

    async def _submit_sale(self):
        try:
            sale_id = await sales_service.register_sale(
                self.pool, self.user["user_id"], self.pay_var.get(), self.cart
            )
            self.set_status(f"Чек №{sale_id} успішно проведено, залишки списано.")
            await self._render_sales_view()
        except Exception as err:
            self.set_status(str(err), is_error=True)

    async def _load_sales(self):
        pay = None if self.s_pay_var.get() == "Усі способи оплати" else self.s_pay_var.get()
        rows = await queries.get_sales(
            self.pool,
            date_from=self.s_from.get().strip() or None,
            date_to=self.s_to.get().strip() or None,
            payment_method=pay,
        )
        cols = ("№ Чека", "Дата і час", "Касир", "Оплата", "Сума, грн", "Валовий прибуток, грн")
        keys = ("sale_id", "sale_datetime", "cashier_name", "payment_method", "total_amount", "gross_profit")
        widths = (70, 160, 160, 170, 110, 150)
        populate_tree(self.tree, cols, keys, rows, widths)

    def _show_selected_sale_items(self):
        sel = self.tree.selection()
        if not sel:
            self.set_status("Оберіть чек у таблиці.", is_error=True)
            return
        sale_id = int(self.tree.item(sel[0], "values")[0])
        asyncio.create_task(self._open_items_modal(f"Позиції чека №{sale_id}", queries.get_sale_items(self.pool, sale_id), is_sale=True))

    # ------------------------------------------------------------------
    # Прибуткові накладні (адміністратор)
    # ------------------------------------------------------------------

    async def _render_invoices_view(self):
        self._clear_parent()
        suppliers = await queries.get_all_suppliers(self.pool)
        sup_map = {s["name"]: s["supplier_id"] for s in suppliers}

        flt = ctk.CTkFrame(self.parent, fg_color="transparent")
        flt.pack(fill="x", padx=10, pady=10)

        self.i_doc = ctk.CTkEntry(flt, placeholder_text="№ накладної", width=130)
        self.i_doc.pack(side="left", padx=(0, 6))

        self.i_from = ctk.CTkEntry(flt, placeholder_text="З (YYYY-MM-DD)", width=115)
        self.i_from.insert(0, str(date.today() - timedelta(days=30)))
        self.i_from.pack(side="left", padx=(0, 6))

        self.i_to = ctk.CTkEntry(flt, placeholder_text="По (YYYY-MM-DD)", width=115)
        self.i_to.insert(0, str(date.today()))
        self.i_to.pack(side="left", padx=(0, 6))

        self.i_sup_var = ctk.StringVar(value="Усі постачальники")
        ctk.CTkOptionMenu(flt, values=["Усі постачальники", *sup_map.keys()], variable=self.i_sup_var, width=180).pack(side="left", padx=(0, 6))

        ctk.CTkButton(flt, text="Знайти", width=80, command=lambda: asyncio.create_task(self._load_invoices(sup_map))).pack(side="left", padx=(0, 6))
        ctk.CTkButton(flt, text="Позиції", width=80, command=self._show_selected_invoice_items).pack(side="right", padx=(6, 0))
        ctk.CTkButton(flt, text="+ Нова накладна", width=140, command=lambda: asyncio.create_task(self._open_new_invoice_modal())).pack(side="right")

        tbl = ctk.CTkFrame(self.parent)
        tbl.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.tree = ttk.Treeview(tbl, selectmode="browse")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(tbl, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)

        await self._load_invoices(sup_map)

    async def _load_invoices(self, sup_map):
        sup_id = sup_map.get(self.i_sup_var.get())
        rows = await queries.get_purchase_invoices(
            self.pool,
            date_from=self.i_from.get().strip() or None,
            date_to=self.i_to.get().strip() or None,
            supplier_id=sup_id,
            doc_number=self.i_doc.get().strip(),
        )
        cols = ("ID", "№ Документа", "Постачальник", "Дата надходження", "Сума, грн", "Примітка")
        keys = ("invoice_id", "doc_number", "supplier_name", "receipt_date", "total_amount", "note")
        widths = (55, 110, 200, 130, 110, 220)
        populate_tree(self.tree, cols, keys, rows, widths)
        self.set_status(f"Знайдено накладних: {len(rows)}")

    def _show_selected_invoice_items(self):
        sel = self.tree.selection()
        if not sel:
            self.set_status("Оберіть накладну у таблиці.", is_error=True)
            return
        inv_id = int(self.tree.item(sel[0], "values")[0])
        asyncio.create_task(self._open_items_modal(f"Позиції накладної ID={inv_id}", queries.get_invoice_items(self.pool, inv_id), is_sale=False))

    async def _open_items_modal(self, title, coro, is_sale):
        rows = await coro
        win = ctk.CTkToplevel(self.parent)
        win.title(title)
        win.geometry("700x360")
        win.grab_set()

        tree = ttk.Treeview(win, selectmode="browse")
        tree.pack(fill="both", expand=True, padx=10, pady=10)
        if is_sale:
            cols = ("Артикул", "Товар", "Од.", "Кількість", "Ціна прод.", "Закуп. ціна", "Сума, грн")
            keys = ("sku", "product_name", "unit", "quantity", "sale_price", "purchase_price_at_sale", "line_total")
        else:
            cols = ("Артикул", "Товар", "Од.", "Кількість", "Закуп. ціна партії", "Сума, грн")
            keys = ("sku", "product_name", "unit", "quantity", "batch_purchase_price", "line_total")
        populate_tree(tree, cols, keys, rows)

    async def _open_new_invoice_modal(self):
        suppliers = await queries.get_all_suppliers(self.pool)
        products = await queries.get_all_products(self.pool)
        if not suppliers or not products:
            self.set_status("Додайте спочатку постачальників і товари.", is_error=True)
            return

        win = ctk.CTkToplevel(self.parent)
        win.title("Оприбуткування товару за накладною")
        win.geometry("620x470")
        win.grab_set()

        sup_map = {s["name"]: s["supplier_id"] for s in suppliers}
        prod_map = {f"{p['sku']} — {p['name']}": p for p in products}
        items = []

        doc_e = ctk.CTkEntry(win, placeholder_text="Номер накладної (напр. ПН-00160)", width=260)
        doc_e.pack(pady=(12, 4))

        sup_var = ctk.StringVar(value=list(sup_map.keys())[0])
        ctk.CTkOptionMenu(win, values=list(sup_map.keys()), variable=sup_var, width=260).pack(pady=4)

        date_e = ctk.CTkEntry(win, placeholder_text="Дата (YYYY-MM-DD)", width=260)
        date_e.insert(0, str(date.today()))
        date_e.pack(pady=4)

        note_e = ctk.CTkEntry(win, placeholder_text="Примітка", width=260)
        note_e.pack(pady=4)

        add_row = ctk.CTkFrame(win, fg_color="transparent")
        add_row.pack(fill="x", padx=20, pady=10)

        prod_var = ctk.StringVar(value=list(prod_map.keys())[0])
        ctk.CTkOptionMenu(add_row, values=list(prod_map.keys()), variable=prod_var, width=260).pack(side="left", padx=(0, 6))
        qty_e = ctk.CTkEntry(add_row, placeholder_text="К-сть", width=80)
        qty_e.pack(side="left", padx=(0, 6))
        price_e = ctk.CTkEntry(add_row, placeholder_text="Ціна партії", width=100)
        price_e.pack(side="left", padx=(0, 6))

        items_lbl = ctk.CTkLabel(win, text="Позицій у накладній: 0 | Сума: 0.00 грн")

        def add_line():
            try:
                p = prod_map[prod_var.get()]
                q = float(qty_e.get())
                pr = float(price_e.get())
                if q <= 0 or pr < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Помилка", "Невірна кількість або ціна.", parent=win)
                return
            items.append({"product_id": p["product_id"], "quantity": q, "batch_purchase_price": pr})
            total = sum(x["quantity"] * x["batch_purchase_price"] for x in items)
            items_lbl.configure(text=f"Позицій у накладній: {len(items)} | Сума: {total:.2f} грн")
            qty_e.delete(0, "end")
            price_e.delete(0, "end")

        ctk.CTkButton(add_row, text="+ Додати", width=80, command=add_line).pack(side="left")
        items_lbl.pack(pady=4)

        def save():
            if not doc_e.get().strip():
                messagebox.showerror("Помилка", "Вкажіть номер накладної.", parent=win)
                return
            asyncio.create_task(_save())

        async def _save():
            try:
                inv_id = await inventory_service.register_purchase_invoice(
                    self.pool,
                    doc_e.get().strip(),
                    sup_map[sup_var.get()],
                    date_e.get().strip(),
                    items,
                    note_e.get().strip(),
                )
                win.destroy()
                self.set_status(f"Прибуткову накладну ID={inv_id} проведено, ціни й залишки оновлено.")
                await self._render_invoices_view()
            except Exception as err:
                messagebox.showerror("Помилка", str(err), parent=win)

        ctk.CTkButton(win, text="Провести накладну", width=220, fg_color="#2d6a4f", command=save).pack(pady=14)
