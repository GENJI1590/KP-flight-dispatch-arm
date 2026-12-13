"""Экран входа в систему."""
import tkinter as tk
from tkinter import ttk

from config import COLORS, COMPANY_NAME
from gui.styles import FONT_BOLD, FONT_SMALL


class LoginWindow(ttk.Frame):
    def __init__(self, parent, on_login):
        super().__init__(parent, style="Page.TFrame")
        self.on_login = on_login
        self.pack(fill="both", expand=True)

        card = tk.Frame(self, bg=COLORS["card"], highlightbackground=COLORS["border"],
                        highlightthickness=1, bd=0)
        card.place(relx=0.5, rely=0.5, anchor="center", width=460, height=440)

        tk.Label(card, text=COMPANY_NAME.upper(), bg=COLORS["card"], fg=COLORS["accent"],
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=40, pady=(36, 6))
        tk.Label(card, text="АРМ диспетчера", bg=COLORS["card"], fg=COLORS["text"],
                 font=("Segoe UI", 22, "bold")).pack(anchor="w", padx=40)
        tk.Label(card, text="Согласование нестандартных рейсов", bg=COLORS["card"],
                 fg=COLORS["muted"], font=FONT_SMALL).pack(anchor="w", padx=40, pady=(4, 24))

        tk.Label(card, text="Логин", bg=COLORS["card"], fg=COLORS["text"],
                 font=FONT_BOLD).pack(anchor="w", padx=40)
        self.login_var = tk.StringVar(value="dispatcher")
        login_entry = ttk.Entry(card, textvariable=self.login_var, width=32)
        login_entry.pack(fill="x", padx=40, pady=(4, 14), ipady=3)

        tk.Label(card, text="Пароль", bg=COLORS["card"], fg=COLORS["text"],
                 font=FONT_BOLD).pack(anchor="w", padx=40)
        self.password_var = tk.StringVar(value="12345")
        password_entry = ttk.Entry(card, textvariable=self.password_var, show="•", width=32)
        password_entry.pack(fill="x", padx=40, pady=(4, 8), ipady=3)

        self.error_var = tk.StringVar(value="")
        tk.Label(card, textvariable=self.error_var, bg=COLORS["card"], fg=COLORS["danger"],
                 font=FONT_SMALL, anchor="w").pack(fill="x", padx=40)

        ttk.Button(card, text="Войти", style="Accent.TButton",
                   command=self.submit).pack(fill="x", padx=40, pady=(10, 14))
        tk.Label(card, text="Демо-доступ: dispatcher / 12345", bg=COLORS["card"],
                 fg=COLORS["muted"], font=FONT_SMALL).pack()

        login_entry.bind("<Return>", lambda _event: self.submit())
        password_entry.bind("<Return>", lambda _event: self.submit())
        login_entry.focus_set()

    def submit(self):
        login = self.login_var.get().strip()
        password = self.password_var.get()
        if not login or not password:
            self.error_var.set("Введите логин и пароль.")
            return
        if not self.on_login(login, password):
            self.error_var.set("Неверный логин или пароль.")
            self.password_var.set("")
