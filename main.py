import asyncio
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

from database import close_pool, create_pool
from ui.login_window import LoginWindow
from ui.main_window import MainWindow


async def run_window(app):
    """Оновлює інтерфейс CustomTkinter всередині асинхронного циклу подій."""
    while app.running:
        try:
            app.update()
        except tk.TclError:
            break
        await asyncio.sleep(0.01)


async def main():
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    try:
        pool = await create_pool()
    except Exception as err:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Помилка підключення до MySQL",
            f"Не вдалося підключитися до бази даних.\nПеревірте .env та запуск MySQL.\n\nДеталі: {err}",
        )
        root.destroy()
        return

    try:
        while True:
            login_win = LoginWindow(pool)
            await run_window(login_win)
            if not login_win.user:
                break

            main_win = MainWindow(pool, login_win.user)
            await run_window(main_win)
            if not main_win.logout_requested:
                break
    finally:
        await close_pool(pool)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
