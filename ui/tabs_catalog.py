import asyncio
from tkinter import messagebox, ttk
import customtkinter as ctk

from config import ROLE_PERMISSIONS, UNITS
from database import queries
from services import inventory_service
from ui import populate_tree


class CatalogTab:
    """Вкладка каталогу товарів, категорій та постачальників."""

    def __init__(self, parent, pool, user, set_status):
        self.parent = parent
        self.pool = pool
        self.user = user
        self.set_status = set_status
        self.perms = ROLE_PERMISSIONS.get(user["role"], set())
        self.categories = []
        self.products_cache = []
        self.mode = "products"

    def show_products(self):
        self.mode = "products"
        asyncio.create_task(self._render_products_view())

    def show_suppliers(self):
        self.mode = "suppliers"
        asyncio.create_task(self._render_suppliers_view())

    def _clear_parent(self):
        for w in self.parent.winfo_children():
            w.destroy()

    # ------------------------------------------------------------------
    # Товари та категорії
    # ------------------------------------------------------------------

    async def _render_products_view(self):
        self._clear_parent()
        self.categories = await queries.get_all_categories(self.pool)

        top = ctk.CTkFrame(self.parent, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=(10, 6))

        self.search_entry = ctk.CTkEntry(
            top, placeholder_text="Пошук за артикулом або назвою...", width=240
        )
        self.search_entry.pack(side="left", padx=(0, 6))
        self.search_entry.bind("<Return>", lambda _e: self._apply_product_filters())

        ctk.CTkButton(
            top, text="Знайти", width=80, command=self._apply_product_filters
        ).pack(side="left", padx=(0, 10))

        cat_names = ["Усі категорії"] + [c["name"] for c in self.categories]
        self.cat_var = ctk.StringVar(value="Усі категорії")
        ctk.CTkOptionMenu(
            top, values=cat_names, variable=self.cat_var,
            width=160, command=lambda _v: self._apply_product_filters(),
        ).pack(side="left", padx=(0, 6))

        self.stock_var = ctk.StringVar(value="Усі залишки")
        ctk.CTkOptionMenu(
            top,
            values=["Усі залишки", "В наявності", "Низький запас", "Відсутні"],
            variable=self.stock_var,
            width=140,
            command=lambda _v: self._apply_product_filters(),
        ).pack(side="left", padx=(0, 6))

        self.sort_var = ctk.StringVar(value="Назва (А-Я)")
        ctk.CTkOptionMenu(
            top,
            values=["Назва (А-Я)", "Назва (Я-А)", "Ціна ↑", "Ціна ↓", "Залишок ↑", "Залишок ↓"],
            variable=self.sort_var,
            width=130,
            command=lambda _v: self._apply_product_filters(),
        ).pack(side="left")

        if "catalog_edit" in self.perms:
            btns = ctk.CTkFrame(self.parent, fg_color="transparent")
            btns.pack(fill="x", padx=10, pady=(0, 6))
            ctk.CTkButton(btns, text="+ Додати товар", width=130, command=lambda: self._open_product_modal()).pack(side="left", padx=(0, 6))
            ctk.CTkButton(btns, text="Редагувати", width=110, command=self._edit_selected_product).pack(side="left", padx=(0, 6))
            ctk.CTkButton(btns, text="Видалити", width=100, fg_color="#9e2a2b", hover_color="#7a1f20", command=self._delete_selected_product).pack(side="left", padx=(0, 12))
            ctk.CTkButton(btns, text="+ Категорія", width=110, command=self._open_category_modal).pack(side="left")

        table_frame = ctk.CTkFrame(self.parent)
        table_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.tree = ttk.Treeview(table_frame, selectmode="browse")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)

        await self._load_products()

    def _apply_product_filters(self):
        asyncio.create_task(self._load_products())

    async def _load_products(self):
        term = self.search_entry.get().strip()
        if term:
            rows = await queries.search_products(self.pool, term)
        else:
            cat_map = {c["name"]: c["category_id"] for c in self.categories}
            cat_id = cat_map.get(self.cat_var.get())
            stock_map = {
                "Усі залишки": "all",
                "В наявності": "in_stock",
                "Низький запас": "low",
                "Відсутні": "out_of_stock",
            }
            sort_map = {
                "Назва (А-Я)": "name_asc",
                "Назва (Я-А)": "name_desc",
                "Ціна ↑": "price_asc",
                "Ціна ↓": "price_desc",
                "Залишок ↑": "stock_asc",
                "Залишок ↓": "stock_desc",
            }
            rows = await queries.get_all_products(
                self.pool,
                category_id=cat_id,
                stock_state=stock_map.get(self.stock_var.get(), "all"),
                sort_by=sort_map.get(self.sort_var.get(), "name_asc"),
            )

        self.products_cache = rows
        if "catalog_edit" in self.perms:
            cols = ("ID", "Артикул", "Найменування", "Категорія", "Од.", "Закуп., грн", "Націнка %", "Роздр., грн", "Залишок", "Мін. запас")
            keys = ("product_id", "sku", "name", "category_name", "unit", "purchase_price", "markup_percent", "retail_price", "stock_qty", "safety_stock")
            widths = (50, 90, 240, 130, 60, 95, 80, 95, 90, 90)
        else:
            cols = ("ID", "Артикул", "Найменування", "Категорія", "Од.", "Роздр. ціна, грн", "Залишок")
            keys = ("product_id", "sku", "name", "category_name", "unit", "retail_price", "stock_qty")
            widths = (55, 100, 280, 150, 70, 120, 100)

        populate_tree(self.tree, cols, keys, rows, widths)
        self.set_status(f"Показано товарів: {len(rows)}")

    def _edit_selected_product(self):
        sel = self.tree.selection()
        if not sel:
            self.set_status("Оберіть товар у таблиці.", is_error=True)
            return
        prod_id = int(self.tree.item(sel[0], "values")[0])
        prod = next((p for p in self.products_cache if p["product_id"] == prod_id), None)
        if prod:
            self._open_product_modal(prod)

    def _delete_selected_product(self):
        sel = self.tree.selection()
        if not sel:
            self.set_status("Оберіть товар для видалення.", is_error=True)
            return
        prod_id = int(self.tree.item(sel[0], "values")[0])
        if messagebox.askyesno("Підтвердження", "Видалити вибраний товар?"):
            asyncio.create_task(self._delete_product(prod_id))

    async def _delete_product(self, prod_id):
        try:
            await queries.delete_product(self.pool, prod_id)
            self.set_status("Товар видалено.")
            await self._load_products()
        except Exception as err:
            self.set_status(f"Неможливо видалити (можливо є у документах): {err}", is_error=True)

    def _open_product_modal(self, product=None):
        win = ctk.CTkToplevel(self.parent)
        win.title("Редагування товару" if product else "Новий товар")
        win.geometry("420x520")
        win.grab_set()

        cat_map = {c["name"]: c["category_id"] for c in self.categories}
        cat_names = list(cat_map.keys())
        if not cat_names:
            messagebox.showwarning("Увага", "Спочатку створіть хоча б одну категорію.")
            win.destroy()
            return

        sku_e = ctk.CTkEntry(win, placeholder_text="Артикул (напр. SN-1042)", width=340)
        name_e = ctk.CTkEntry(win, placeholder_text="Найменування товару", width=340)
        cat_var = ctk.StringVar(value=product["category_name"] if product else cat_names[0])
        unit_var = ctk.StringVar(value=product["unit"] if product else UNITS[0])
        pp_e = ctk.CTkEntry(win, placeholder_text="Закупівельна ціна, грн", width=340)
        m_e = ctk.CTkEntry(win, placeholder_text="Націнка, %", width=340)
        stock_e = ctk.CTkEntry(win, placeholder_text="Залишок на складі", width=340)
        safe_e = ctk.CTkEntry(win, placeholder_text="Страховий запас (Zs)", width=340)

        if product:
            sku_e.insert(0, product["sku"])
            name_e.insert(0, product["name"])
            pp_e.insert(0, str(product["purchase_price"]))
            m_e.insert(0, str(product["markup_percent"]))
            stock_e.insert(0, str(product["stock_qty"]))
            safe_e.insert(0, str(product["safety_stock"]))
        else:
            m_e.insert(0, "25")
            stock_e.insert(0, "0")
            safe_e.insert(0, "0")

        for label, widget in [
            ("Артикул:", sku_e),
            ("Найменування:", name_e),
            ("Категорія:", ctk.CTkOptionMenu(win, values=cat_names, variable=cat_var, width=340)),
            ("Одиниця виміру:", ctk.CTkOptionMenu(win, values=list(UNITS), variable=unit_var, width=340)),
            ("Закупівельна ціна:", pp_e),
            ("Націнка (%):", m_e),
            ("Поточний залишок:", stock_e),
            ("Страховий запас:", safe_e),
        ]:
            ctk.CTkLabel(win, text=label).pack(anchor="w", padx=40, pady=(6, 0))
            widget.pack(padx=40, pady=2)

        def save():
            asyncio.create_task(_save())

        async def _save():
            try:
                await inventory_service.save_product(
                    self.pool,
                    sku_e.get().strip(),
                    name_e.get().strip(),
                    cat_map[cat_var.get()],
                    unit_var.get(),
                    pp_e.get(),
                    m_e.get(),
                    stock_e.get(),
                    safe_e.get(),
                    product_id=product["product_id"] if product else None,
                )
                win.destroy()
                self.set_status("Товар успішно збережено.")
                await self._load_products()
            except Exception as err:
                messagebox.showerror("Помилка", str(err), parent=win)

        ctk.CTkButton(win, text="Зберегти", width=200, command=save).pack(pady=16)

    def _open_category_modal(self):
        win = ctk.CTkToplevel(self.parent)
        win.title("Нова категорія")
        win.geometry("360x220")
        win.grab_set()

        name_e = ctk.CTkEntry(win, placeholder_text="Назва категорії", width=300)
        desc_e = ctk.CTkEntry(win, placeholder_text="Опис (необов'язково)", width=300)
        name_e.pack(pady=(20, 8))
        desc_e.pack(pady=8)

        def save():
            if not name_e.get().strip():
                return
            asyncio.create_task(_save())

        async def _save():
            try:
                await queries.add_category(self.pool, name_e.get().strip(), desc_e.get().strip())
                win.destroy()
                self.set_status("Категорію додано.")
                await self._render_products_view()
            except Exception as err:
                messagebox.showerror("Помилка", str(err), parent=win)

        ctk.CTkButton(win, text="Додати", width=160, command=save).pack(pady=14)

    # ------------------------------------------------------------------
    # Постачальники
    # ------------------------------------------------------------------

    async def _render_suppliers_view(self):
        self._clear_parent()

        top = ctk.CTkFrame(self.parent, fg_color="transparent")
        top.pack(fill="x", padx=10, pady=10)

        self.sup_search = ctk.CTkEntry(top, placeholder_text="Пошук за назвою або телефоном...", width=260)
        self.sup_search.pack(side="left", padx=(0, 8))
        self.sup_search.bind("<Return>", lambda _e: asyncio.create_task(self._load_suppliers()))

        ctk.CTkButton(top, text="Знайти", width=90, command=lambda: asyncio.create_task(self._load_suppliers())).pack(side="left", padx=(0, 12))
        ctk.CTkButton(top, text="+ Додати постачальника", width=170, command=self._open_supplier_modal).pack(side="right")

        table_frame = ctk.CTkFrame(self.parent)
        table_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.tree = ttk.Treeview(table_frame, selectmode="browse")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)

        await self._load_suppliers()

    async def _load_suppliers(self):
        term = self.sup_search.get().strip()
        rows = await (queries.search_suppliers(self.pool, term) if term else queries.get_all_suppliers(self.pool))
        cols = ("ID", "Найменування контрагента", "Контактна особа", "Телефон", "Email", "Доставка (діб)")
        keys = ("supplier_id", "name", "contact_person", "phone", "email", "avg_delivery_days")
        widths = (50, 220, 160, 130, 170, 110)
        populate_tree(self.tree, cols, keys, rows, widths)
        self.set_status(f"Постачальників: {len(rows)}")

    def _open_supplier_modal(self):
        win = ctk.CTkToplevel(self.parent)
        win.title("Новий постачальник")
        win.geometry("380x360")
        win.grab_set()

        entries = []
        for placeholder in [
            "Найменування контрагента *",
            "Контактна особа",
            "Телефон",
            "Email",
            "Середній термін доставки (діб)",
        ]:
            e = ctk.CTkEntry(win, placeholder_text=placeholder, width=310)
            e.pack(pady=7)
            entries.append(e)
        entries[-1].insert(0, "3")

        def save():
            if not entries[0].get().strip():
                messagebox.showerror("Помилка", "Вкажіть назву постачальника.", parent=win)
                return
            asyncio.create_task(_save())

        async def _save():
            try:
                days = int(entries[4].get() or 3)
                await queries.add_supplier(
                    self.pool,
                    entries[0].get().strip(),
                    entries[1].get().strip(),
                    entries[2].get().strip(),
                    entries[3].get().strip(),
                    days,
                )
                win.destroy()
                self.set_status("Постачальника зареєстровано.")
                await self._load_suppliers()
            except Exception as err:
                messagebox.showerror("Помилка", str(err), parent=win)

        ctk.CTkButton(win, text="Зберегти", width=180, command=save).pack(pady=14)
