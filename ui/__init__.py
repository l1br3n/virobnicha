from tkinter import ttk


def apply_treeview_style():
    """Налаштовує темну тему для таблиць ttk.Treeview."""
    style = ttk.Style()
    style.theme_use("default")
    style.configure(
        "Treeview",
        background="#2b2b2b",
        foreground="white",
        rowheight=28,
        fieldbackground="#2b2b2b",
        borderwidth=0,
    )
    style.map("Treeview", background=[("selected", "#1f538d")])
    style.configure(
        "Treeview.Heading",
        background="#3b3f42",
        foreground="white",
        relief="flat",
        font=("Segoe UI", 10, "bold"),
    )
    style.map("Treeview.Heading", background=[("active", "#4b5054")])


def populate_tree(tree, columns, keys, rows, widths=None):
    """Очищує таблицю, задає колонки та заповнює її рядками даних."""
    tree.delete(*tree.get_children())
    tree["columns"] = columns
    tree["show"] = "headings"
    for idx, col in enumerate(columns):
        tree.heading(col, text=col)
        w = widths[idx] if widths and idx < len(widths) else 130
        anchor = "w" if idx in (1, 2) else "center"
        tree.column(col, width=w, anchor=anchor)

    for row in rows:
        values = [row.get(k, "") if row.get(k) is not None else "" for k in keys]
        tree.insert("", "end", values=values)
