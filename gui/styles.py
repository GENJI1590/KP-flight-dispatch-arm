"""Единая светлая тема и общие элементы интерфейса."""
import tkinter as tk
from tkinter import ttk

from config import COLORS

FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")
FONT_SMALL = ("Segoe UI", 9)
FONT_TITLE = ("Segoe UI", 18, "bold")
FONT_CARD = ("Segoe UI", 22, "bold")


def apply_styles(root):
    root.configure(bg=COLORS["bg"])
    root.option_add("*Font", ("Segoe UI", 10))
    root.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))

    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure(".", font=FONT, background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Page.TFrame", background=COLORS["bg"])
    style.configure("Card.TFrame", background=COLORS["card"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("Card.TLabel", background=COLORS["card"], foreground=COLORS["text"])
    style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["muted"])
    style.configure("CardMuted.TLabel", background=COLORS["card"], foreground=COLORS["muted"])
    style.configure("Title.TLabel", background=COLORS["bg"], foreground=COLORS["text"],
                    font=FONT_TITLE)
    style.configure("Subtitle.TLabel", background=COLORS["bg"], foreground=COLORS["muted"],
                    font=FONT_SMALL)
    style.configure("CardTitle.TLabel", background=COLORS["card"], foreground=COLORS["muted"],
                    font=FONT_SMALL)
    style.configure("CardValue.TLabel", background=COLORS["card"], foreground=COLORS["accent"],
                    font=FONT_CARD)
    style.configure("CardValueDark.TLabel", background=COLORS["card"],
                    foreground=COLORS["text"], font=FONT_CARD)
    style.configure("Form.TLabel", background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("Hint.TLabel", background=COLORS["bg"], foreground=COLORS["muted"],
                    font=FONT_SMALL)
    style.configure("Status.TLabel", background=COLORS["bg"], foreground=COLORS["muted"],
                    font=FONT_SMALL)

    style.configure("TButton", padding=(12, 7), font=FONT)
    style.configure("Accent.TButton", background=COLORS["accent"], foreground="white",
                    borderwidth=0, focusthickness=0, padding=(14, 8))
    style.map("Accent.TButton",
              background=[("active", COLORS["accent_dark"]), ("disabled", "#A9BEEA")],
              foreground=[("disabled", "#F2F5FB")])
    style.configure("Secondary.TButton", background="#E8EDF5", foreground=COLORS["text"],
                    borderwidth=0, focusthickness=0, padding=(12, 8))
    style.map("Secondary.TButton", background=[("active", "#D8E1EE")])
    style.configure("Danger.TButton", background=COLORS["danger"], foreground="white",
                    borderwidth=0, focusthickness=0, padding=(12, 8))
    style.map("Danger.TButton", background=[("active", "#A93226"), ("disabled", "#E6B4AE")],
              foreground=[("disabled", "#FBF3F2")])

    style.configure("TEntry", padding=6, fieldbackground="white")
    style.configure("TCombobox", padding=4)
    style.configure("TSpinbox", padding=4)

    style.configure("Treeview", background="white", fieldbackground="white",
                    foreground=COLORS["text"], rowheight=28, font=FONT, borderwidth=0)
    style.configure("Treeview.Heading", background=COLORS["table_head"],
                    foreground=COLORS["text"], font=FONT_BOLD, padding=(6, 6), relief="flat")
    style.map("Treeview.Heading", background=[("active", "#DCE4F0")])
    style.map("Treeview", background=[("selected", "#DCE8FF")],
              foreground=[("selected", COLORS["text"])])
    style.configure("Trips.Treeview", background="white", fieldbackground="white",
                    foreground=COLORS["text"], rowheight=28, font=("Segoe UI", 9),
                    borderwidth=0)
    style.map("Trips.Treeview", background=[("selected", "#DCE8FF")],
              foreground=[("selected", COLORS["text"])])

    style.configure("TNotebook", background=COLORS["bg"], borderwidth=0,
                    tabmargins=(0, 0, 0, 0))
    style.configure("TNotebook.Tab", background="#E8EDF5", foreground=COLORS["text"],
                    padding=(18, 8), font=("Segoe UI", 10))
    style.map("TNotebook.Tab", background=[("selected", COLORS["card"])],
              foreground=[("selected", COLORS["accent"])])

    style.configure("TLabelframe", background=COLORS["bg"], borderwidth=1,
                    relief="solid", bordercolor=COLORS["border"])
    style.configure("TLabelframe.Label", background=COLORS["bg"], font=FONT_BOLD)
    style.configure("TSeparator", background=COLORS["border"])
    style.configure("Vertical.TScrollbar", background="#C9D3DF", troughcolor=COLORS["bg"])


def stat_card(parent, title):
    frame = tk.Frame(parent, bg=COLORS["card"], highlightbackground=COLORS["border"],
                     highlightthickness=1, bd=0)
    tk.Label(frame, text=title, bg=COLORS["card"], fg=COLORS["muted"],
             font=FONT_SMALL, anchor="w").pack(fill="x", padx=16, pady=(12, 0))
    value = tk.Label(frame, text="0", bg=COLORS["card"], fg=COLORS["accent"],
                     font=FONT_CARD, anchor="w")
    value.pack(fill="x", padx=16, pady=(0, 12))
    return frame, value


def make_tree(parent, columns, headings, widths, height=10, anchor="w"):
    """Treeview с вертикальной прокруткой, размещённый через grid."""
    container = ttk.Frame(parent)
    tree = ttk.Treeview(container, columns=columns, show="headings", height=height)
    for column, heading, width in zip(columns, headings, widths):
        tree.heading(column, text=heading, anchor="w")
        tree.column(column, width=width, minwidth=50, anchor=anchor, stretch=True)
    tree.grid(row=0, column=0, sticky="nsew")
    scrollbar = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scrollbar.set)
    scrollbar.grid(row=0, column=1, sticky="ns")
    container.rowconfigure(0, weight=1)
    container.columnconfigure(0, weight=1)
    return container, tree


def center_window(window, width, height, parent=None):
    window.update_idletasks()
    if parent is not None and parent.winfo_exists():
        x = parent.winfo_rootx() + max((parent.winfo_width() - width) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - height) // 2, 0)
    else:
        x = (window.winfo_screenwidth() - width) // 2
        y = (window.winfo_screenheight() - height) // 2
    window.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")

