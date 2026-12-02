import asyncio
from tkinter import messagebox, ttk
import customtkinter as ctk

from config import COMPANY_NAME, ROLE_ADMIN, ROLE_PERMISSIONS, ROLE_SELLER
from database import queries
from ui import apply_treeview_style, populate_tree
from ui.tabs_analytics import AnalyticsTab
from ui.tabs_catalog import CatalogTab
from ui.tabs_operations import OperationsTab


class MainWindow(ctk.CTk):
    """Головне вікно системи з рольовою навігацією."""

    def __init__(self, pool, user):
        super().__init__()
        self.pool = pool
        self.user = user
        self.perms = ROLE_PERMISSIONS.get(user["role"], set())
        self.running = True
        self.logout_requested = False

        self.title(f"{COMPANY_NAME} — Облік складу та ABC-аналіз")
        self.geometry("1220x720")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        apply_treeview_style()

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self._build_sidebar()
        self._build_content_area()

        self.catalog_tab = CatalogTab(self.content_frame, self.pool, self.user, self.set_status)
        self.operations_tab = OperationsTab(self.content_frame, self.pool, self.user, self.set_status)
        self.analytics_tab = AnalyticsTab(self.content_frame, self.pool, self.set_status)

        self.catalog_tab.show_products()

    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_rowconfigure(20, weight=1)

        ctk.CTkLabel(
            sidebar, text="Склад та Аналітика", font=ctk.CTkFont(size=18, weight="bold")
        ).grid(row=0, column=0, padx=20, pady=(20, 4))

        ctk.CTkLabel(
            sidebar,
            text=f"{self.user['full_name']}\n({self.user['role']})",
            text_color="gray75",
            font=ctk.CTkFont(size=12),
        ).grid(row=1, column=0, padx=20, pady=(0, 20))

        nav_items = [
            ("Каталог товарів", lambda: self.catalog_tab.show_products(), "catalog_view"),
            ("Продажі (чеки)", lambda: self.operations_tab.show_sales(), "sales_create"),
            ("Прибуткові накладні", lambda: self.operations_tab.show_invoices(), "invoices_manage"),
            ("Постачальники", lambda: self.catalog_tab.show_suppliers(), "suppliers_manage"),
            ("Аналітика та звіти", lambda: self.analytics_tab.show(), "analytics_view"),
            ("Користувачі", self._show_users_modal, "users_manage"),
        ]

        row_idx = 2
        for text, cmd, perm in nav_items:
            if perm in self.perms:
                ctk.CTkButton(sidebar, text=text, width=180, command=cmd).grid(
                    row=row_idx, column=0, padx=20, pady=6
                )
                row_idx += 1

        ctk.CTkButton(
            sidebar, text="Вийти з акаунту", width=180,
            fg_color="gray35", hover_color="gray25", command=self._logout,
        ).grid(row=21, column=0, padx=20, pady=18)

    def _build_content_area(self):
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        right.grid_rowconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)

        self.content_frame = ctk.CTkFrame(right)
        self.content_frame.grid(row=0, column=0, sticky="nsew")

        self.status_label = ctk.CTkLabel(right, text="Готово до роботи", anchor="w")
        self.status_label.grid(row=1, column=0, sticky="ew", padx=6, pady=(6, 0))

    def set_status(self, text, is_error=False):
        self.status_label.configure(
            text=text, text_color="#ff6b6b" if is_error else "#52b788"
        )

    def _show_users_modal(self):
        asyncio.create_task(self._open_users_modal())

    async def _open_users_modal(self):
        users = await queries.get_all_users(self.pool)
        win = ctk.CTkToplevel(self)
        win.title("Користувачі системи")
        win.geometry("560x420")
        win.grab_set()

        tree = ttk.Treeview(win, selectmode="browse", height=8)
        tree.pack(fill="both", expand=True, padx=10, pady=10)
        populate_tree(tree, ("ID", "ПІБ", "Логін", "Роль"), ("user_id", "full_name", "login", "role"), users)

        form = ctk.CTkFrame(win, fg_color="transparent")
        form.pack(fill="x", padx=10, pady=(0, 10))

        name_e = ctk.CTkEntry(form, placeholder_text="Прізвище та ініціали", width=150)
        login_e = ctk.CTkEntry(form, placeholder_text="Логін", width=110)
        pass_e = ctk.CTkEntry(form, placeholder_text="Пароль", show="*", width=110)
        role_var = ctk.StringVar(value=ROLE_SELLER)

        name_e.pack(side="left", padx=3)
        login_e.pack(side="left", padx=3)
        pass_e.pack(side="left", padx=3)
        ctk.CTkOptionMenu(form, values=[ROLE_SELLER, ROLE_ADMIN], variable=role_var, width=140).pack(side="left", padx=3)

        def add():
            if not name_e.get().strip() or not login_e.get().strip() or not pass_e.get():
                messagebox.showerror("Помилка", "Заповніть усі поля.", parent=win)
                return
            asyncio.create_task(_add())

        async def _add():
            try:
                await queries.add_user(self.pool, name_e.get().strip(), login_e.get().strip(), pass_e.get(), role_var.get())
                updated = await queries.get_all_users(self.pool)
                populate_tree(tree, ("ID", "ПІБ", "Логін", "Роль"), ("user_id", "full_name", "login", "role"), updated)
                name_e.delete(0, "end")
                login_e.delete(0, "end")
                pass_e.delete(0, "end")
            except Exception as err:
                messagebox.showerror("Помилка", str(err), parent=win)

        ctk.CTkButton(win, text="+ Додати користувача", width=180, command=add).pack(pady=(0, 12))

    def _logout(self):
        self.logout_requested = True
        self._on_close()

    def _on_close(self):
        self.running = False
        self.destroy()
