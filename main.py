"""Точка входа АРМ диспетчера согласования нестандартных рейсов."""
import argparse
import ctypes
import sys
import tkinter as tk
from tkinter import messagebox

from config import APP_TITLE, WINDOW_HEIGHT, WINDOW_WIDTH
from database.db_manager import DatabaseManager
from gui.login_window import LoginWindow
from gui.main_window import MainWindow
from gui.styles import apply_styles, center_window


class Application:
    def __init__(self, root, demo=False, screen=None):
        self.root = root
        self.db = DatabaseManager()
        self.db.init_db()
        self.user = None
        self.login_window = None
        self.main_window = None
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.show_login()
        if demo:
            if not self.login("dispatcher", "12345", screen or "requests"):
                raise RuntimeError("Не удалось выполнить демонстрационный вход.")

    def show_login(self):
        if self.main_window is not None:
            self.main_window.destroy()
            self.main_window = None
        self.user = None
        self.login_window = LoginWindow(self.root, self.login)

    def login(self, login, password, screen="requests"):
        user = self.db.authenticate(login, password)
        if not user:
            return False
        self.user = user
        if self.login_window is not None:
            self.login_window.destroy()
            self.login_window = None
        self.main_window = MainWindow(self.root, self.db, user, self.logout)
        self.main_window.show_screen(screen or "requests")
        return True

    def logout(self):
        self.db.close()
        self.db.connect()
        self.show_login()

    def close(self):
        self.db.close()
        self.root.destroy()


def _set_dpi_awareness():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def create_app(demo=False, screen=None):
    """Создаёт приложение и возвращает корневое окно (используется и для снимков)."""
    _set_dpi_awareness()
    root = tk.Tk()
    root.title(APP_TITLE)
    apply_styles(root)
    root.minsize(1200, 760)
    center_window(root, WINDOW_WIDTH, WINDOW_HEIGHT)
    root.app = Application(root, demo=demo, screen=screen)
    return root


def main():
    parser = argparse.ArgumentParser(description=APP_TITLE)
    parser.add_argument("--demo", action="store_true",
                        help="автоматический вход dispatcher/12345")
    parser.add_argument("--screen", choices=["requests", "trips", "references", "reports"],
                        help="начальный экран")
    args = parser.parse_args()
    try:
        root = create_app(demo=args.demo, screen=args.screen)
    except Exception as exc:  # вывод понятной ошибки при старте
        messagebox.showerror("Ошибка запуска", str(exc))
        raise
    root.mainloop()


if __name__ == "__main__":
    sys.exit(main())
