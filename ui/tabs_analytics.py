import asyncio
from datetime import date, timedelta
from tkinter import filedialog, messagebox, ttk
import tkinter as tk
import customtkinter as ctk

from config import DEFAULT_DEMAND_DAYS, ILLIQUID_DAYS
from services import analytics_service, export_service
from ui import populate_tree

REPORT_MODES = [
    "ABC-аналіз та критичні залишки",
    "Критичні залишки та замовлення",
    "Відомість складських залишків",
    "Динаміка продажів і прибуток",
    "Неліквідні («мертві») залишки",
    "Порівняння постачальників",
]


class AnalyticsTab:
    """Вкладка економічної аналітики, графіків та експорту звітів у XLSX."""

    def __init__(self, parent, pool, set_status):
        self.parent = parent
        self.pool = pool
        self.set_status = set_status
        self.last_data = None
        self.last_mode = REPORT_MODES[0]

    def show(self):
        for w in self.parent.winfo_children():
            w.destroy()

        ctrl = ctk.CTkFrame(self.parent, fg_color="transparent")
        ctrl.pack(fill="x", padx=10, pady=(10, 6))

        self.mode_var = ctk.StringVar(value=REPORT_MODES[0])
        ctk.CTkOptionMenu(
            ctrl, values=REPORT_MODES, variable=self.mode_var, width=250,
            command=lambda _v: self.run_report(),
        ).pack(side="left", padx=(0, 8))

        self.from_e = ctk.CTkEntry(ctrl, placeholder_text="З (YYYY-MM-DD)", width=110)
        self.from_e.insert(0, str(date.today() - timedelta(days=30)))
        self.from_e.pack(side="left", padx=(0, 6))

        self.to_e = ctk.CTkEntry(ctrl, placeholder_text="По (YYYY-MM-DD)", width=110)
        self.to_e.insert(0, str(date.today()))
        self.to_e.pack(side="left", padx=(0, 6))

        self.days_e = ctk.CTkEntry(ctrl, placeholder_text="T (днів)", width=65)
        self.days_e.insert(0, str(DEFAULT_DEMAND_DAYS))
        self.days_e.pack(side="left", padx=(0, 8))

        ctk.CTkButton(ctrl, text="Сформувати", width=110, command=self.run_report).pack(side="left", padx=(0, 8))
        ctk.CTkButton(ctrl, text="Експорт XLSX", width=120, fg_color="#1d3557", command=self.export_current).pack(side="right")

        self.summary_label = ctk.CTkLabel(self.parent, text="", font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
        self.summary_label.pack(fill="x", padx=12, pady=(2, 4))

        self.chart_canvas = tk.Canvas(self.parent, height=130, bg="#242424", highlightthickness=0)
        self.chart_canvas.pack(fill="x", padx=10, pady=(0, 6))

        tbl = ctk.CTkFrame(self.parent)
        tbl.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.tree = ttk.Treeview(tbl, selectmode="browse")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(tbl, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)

        self.run_report()

    def run_report(self):
        asyncio.create_task(self._load_report())

    async def _load_report(self):
        mode = self.mode_var.get()
        self.last_mode = mode
        d_from = self.from_e.get().strip() or str(date.today() - timedelta(days=30))
        d_to = self.to_e.get().strip() or str(date.today())
        days_t = int(self.days_e.get() or DEFAULT_DEMAND_DAYS)

        self.chart_canvas.delete("all")

        if mode == "ABC-аналіз та критичні залишки":
            data = await analytics_service.run_combined_abc_and_stock_report(self.pool, d_from, d_to, days_t)
            self.last_data = data
            if not data["items"]:
                populate_tree(self.tree, ("Інформація",), ("msg",), [{"msg": "Дані про продажі за вказаний період відсутні."}])
                self.summary_label.configure(text="Продажі за обраний період відсутні.")
                self.set_status("Дані для ABC-аналізу відсутні.", is_error=True)
                return

            cols = ("№", "Артикул", "Найменування", "Виторг, грн", "Частка %", "Накоп. %", "ABC", "Залишок", "Ds/день", "Точка Zc", "Статус")
            keys = ("pos", "sku", "name", "revenue", "share", "cumulative_share", "abc_group", "stock_qty", "daily_demand", "reorder_point", "status_text")
            widths = (40, 80, 210, 95, 75, 75, 45, 75, 70, 75, 130)
            populate_tree(self.tree, cols, keys, data["items"], widths)

            g = data["groups"]
            self.summary_label.configure(
                text=f"Виторг: {data['total_revenue']:.2f} грн | A: {g['A']['count']} поз. ({g['A']['share']:.1f}%) | B: {g['B']['count']} поз. ({g['B']['share']:.1f}%) | C: {g['C']['count']} поз. ({g['C']['share']:.1f}%)"
            )
            self._draw_bar_chart([
                ("Група A", g["A"]["revenue"], "#2a9d8f"),
                ("Група B", g["B"]["revenue"], "#e9c46a"),
                ("Група C", g["C"]["revenue"], "#e76f51"),
            ])

        elif mode == "Критичні залишки та замовлення":
            rows = await analytics_service.calculate_critical_stocks(self.pool, days_t, only_critical=True)
            self.last_data = rows
            cols = ("Артикул", "Найменування", "Постачальник", "Доставка", "Залишок", "Ds/день", "Точка Zc", "Замовити", "Сума, грн")
            keys = ("sku", "name", "supplier_name", "avg_delivery_days", "stock_qty", "daily_demand", "reorder_point", "recommended_qty", "estimated_cost")
            populate_tree(self.tree, cols, keys, rows)
            total_ord = sum(r["estimated_cost"] for r in rows)
            self.summary_label.configure(text=f"Критичних позицій: {len(rows)} | Орієнтовна сума замовлення: {total_ord:.2f} грн")
            self._draw_bar_chart([(r["sku"], r["estimated_cost"], "#e76f51") for r in rows[:6]])

        elif mode == "Відомість складських залишків":
            data = await analytics_service.get_stock_balance_report(self.pool)
            self.last_data = data
            cols = ("Артикул", "Найменування", "Категорія", "Од.", "Залишок", "Закуп. ціна", "Роздр. ціна", "Вартість (закуп.)", "Вартість (роздр.)")
            keys = ("sku", "name", "category_name", "unit", "stock_qty", "purchase_price", "retail_price", "purchase_value", "retail_value")
            populate_tree(self.tree, cols, keys, data["items"])
            self.summary_label.configure(
                text=f"Вартість складу — в закуп. цінах: {data['total_purchase_value']:.2f} грн | в роздр. цінах: {data['total_retail_value']:.2f} грн"
            )
            self._draw_bar_chart([
                ("Закуп. вартість", data["total_purchase_value"], "#457b9d"),
                ("Роздр. вартість", data["total_retail_value"], "#2a9d8f"),
            ])

        elif mode == "Динаміка продажів і прибуток":
            data = await analytics_service.get_sales_profit_report(self.pool, d_from, d_to)
            self.last_data = data
            cols = ("Категорія", "Чеків", "Кількість", "Виторг, грн", "Собівартість, грн", "Валовий прибуток, грн")
            keys = ("category_name", "receipts_count", "total_qty", "total_revenue", "total_cost", "gross_profit")
            populate_tree(self.tree, cols, keys, data["by_category"])
            self.summary_label.configure(
                text=f"Виторг: {data['total_revenue']:.2f} грн | Собівартість: {data['total_cost']:.2f} грн | Валовий прибуток: {data['total_profit']:.2f} грн"
            )
            self._draw_bar_chart([(r["period_label"], float(r["total_revenue"]), "#4cc9f0") for r in data["dynamics"][-8:]])

        elif mode == "Неліквідні («мертві») залишки":
            data = await analytics_service.get_illiquid_report(self.pool, ILLIQUID_DAYS)
            self.last_data = data
            cols = ("Артикул", "Найменування", "Категорія", "Залишок", "Закуп. ціна", "Заморожено, грн", "Останній продаж", "Днів без руху")
            keys = ("sku", "name", "category_name", "stock_qty", "purchase_price", "frozen_amount", "last_sale_date", "days_without_sale")
            populate_tree(self.tree, cols, keys, data["items"])
            self.summary_label.configure(text=f"Неліквідів (> {ILLIQUID_DAYS} дн.): {len(data['items'])} | Заморожено коштів: {data['total_frozen']:.2f} грн")
            self._draw_bar_chart([(r["sku"], float(r["frozen_amount"]), "#e63946") for r in data["items"][:6]])

        elif mode == "Порівняння постачальників":
            rows = await analytics_service.get_supplier_comparison_report(self.pool)
            self.last_data = rows
            cols = ("Артикул", "Товар", "Постачальник", "Доставка (дн.)", "Мін. ціна", "Сер. ціна", "Поставлено к-сть", "Сума поставок")
            keys = ("sku", "product_name", "supplier_name", "avg_delivery_days", "min_price", "avg_price", "total_qty", "total_amount")
            populate_tree(self.tree, cols, keys, rows)
            self.summary_label.configure(text=f"Записів порівняння постачальників: {len(rows)}")

        self.set_status(f"Звіт «{mode}» оновлено.")

    def _draw_bar_chart(self, bars):
        """Малює компактну діаграму на Canvas без зовнішніх бібліотек."""
        if not bars:
            return
        self.chart_canvas.update_idletasks()
        w = max(self.chart_canvas.winfo_width(), 600)
        h = 130
        max_val = max((v for _, v, _ in bars), default=0) or 1
        bar_w = min(90, max(35, (w - 80) // max(len(bars), 1) - 20))
        start_x = 40

        for idx, (label, val, color) in enumerate(bars):
            x0 = start_x + idx * (bar_w + 25)
            x1 = x0 + bar_w
            bar_h = int((val / max_val) * 75)
            y1 = h - 25
            y0 = y1 - bar_h
            self.chart_canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
            self.chart_canvas.create_text((x0 + x1) // 2, y0 - 10, text=f"{val:,.0f}", fill="white", font=("Segoe UI", 8))
            self.chart_canvas.create_text((x0 + x1) // 2, h - 12, text=str(label)[:14], fill="#cccccc", font=("Segoe UI", 8))

    def export_current(self):
        if self.last_data is None:
            self.set_status("Спочатку сформуйте звіт.", is_error=True)
            return
        if self.last_mode == "Порівняння постачальників":
            messagebox.showinfo("Експорт", "Для експорту в XLSX оберіть один із 5 звітів табл. 3.2.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel файли", "*.xlsx")],
            title="Зберегти звіт у Excel",
        )
        if not path:
            return

        d_from = self.from_e.get().strip()
        d_to = self.to_e.get().strip()
        try:
            if self.last_mode == "ABC-аналіз та критичні залишки":
                export_service.export_abc_analysis_xlsx(path, self.last_data, d_from, d_to)
            elif self.last_mode == "Критичні залишки та замовлення":
                export_service.export_critical_stocks_xlsx(path, self.last_data)
            elif self.last_mode == "Відомість складських залишків":
                export_service.export_stock_balance_xlsx(path, self.last_data)
            elif self.last_mode == "Динаміка продажів і прибуток":
                export_service.export_sales_profit_xlsx(path, self.last_data, d_from, d_to)
            elif self.last_mode == "Неліквідні («мертві») залишки":
                export_service.export_illiquid_xlsx(path, self.last_data)
            self.set_status(f"Звіт збережено: {path}")
        except Exception as err:
            messagebox.showerror("Помилка експорту", str(err))
