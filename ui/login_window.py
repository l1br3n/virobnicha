import asyncio
import customtkinter as ctk
from config import COMPANY_NAME
from services import inventory_service


class LoginWindow(ctk.CTk):
    """Вікно авторизації користувача."""

    def __init__(self, pool):
        super().__init__()
        self.pool = pool
        self.user = None
        self.running = True

        self.title("Вхід у систему")
        self.geometry("400x320")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        frame = ctk.CTkFrame(self)
        frame.pack(fill="both", expand=True, padx=24, pady=24)

        ctk.CTkLabel(
            frame,
            text=COMPANY_NAME,
            font=ctk.CTkFont(size=15, weight="bold"),
        ).pack(pady=(10, 4))
        ctk.CTkLabel(
            frame,
            text="Інформаційна система обліку товарів",
            font=ctk.CTkFont(size=12),
            text_color="gray75",
        ).pack(pady=(0, 18))

        self.login_entry = ctk.CTkEntry(frame, placeholder_text="Логін", width=260)
        self.login_entry.pack(pady=6)

        self.password_entry = ctk.CTkEntry(
            frame, placeholder_text="Пароль", show="*", width=260
        )
        self.password_entry.pack(pady=6)
        self.password_entry.bind("<Return>", lambda _e: self._start_login())

        self.login_btn = ctk.CTkButton(
            frame, text="Увійти", width=260, command=self._start_login
        )
        self.login_btn.pack(pady=(14, 8))

        self.status_label = ctk.CTkLabel(frame, text="", text_color="#ff6b6b")
        self.status_label.pack(pady=4)

        self.login_entry.focus()

    def _on_close(self):
        self.running = False
        self.destroy()

    def _start_login(self):
        asyncio.create_task(self._login())

    async def _login(self):
        login = self.login_entry.get().strip()
        password = self.password_entry.get()
        if not login or not password:
            self.status_label.configure(text="Введіть логін і пароль.")
            return

        self.login_btn.configure(state="disabled")
        try:
            user = await inventory_service.authenticate_user(self.pool, login, password)
            if not user:
                self.status_label.configure(text="Невірний логін або пароль.")
                return
            self.user = user
            self.running = False
            self.destroy()
        except Exception as err:
            self.status_label.configure(text=f"Помилка БД: {err}")
        finally:
            if self.running:
                self.login_btn.configure(state="normal")
