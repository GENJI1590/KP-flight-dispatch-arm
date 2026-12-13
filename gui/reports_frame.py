"""Экран отчётов и экспорта."""
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from config import EXPORT_DIR, format_date, parse_date
from gui.styles import make_tree
from gui.export import export_to_csv, export_to_excel

REPORT_TYPES = {
    "Р1. Сводка по заявкам за период": "requests",
    "Р2. Загрузка транспорта и водителей": "fleet",
    "Р3. Причины отказов": "rejections",
}


class ReportsFrame(ttk.Frame):
    def __init__(self, parent, db, user):
        super().__init__(parent, style="Page.TFrame")
        self.db = db
        self.user = user
        self.current_report = None
        self.period_text = ""
        self._build()
        self._show_placeholder()

    def _build(self):
        controls = ttk.Frame(self, style="Page.TFrame")
        controls.pack(fill="x", pady=(0, 12))
        ttk.Label(controls, text="Период с", style="Form.TLabel").pack(side="left")
        self.date_from = tk.StringVar(value=(date.today() - timedelta(days=30)).isoformat())
        ttk.Entry(controls, textvariable=self.date_from, width=13).pack(side="left", padx=(6, 10))
        ttk.Label(controls, text="по", style="Form.TLabel").pack(side="left")
        self.date_to = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(controls, textvariable=self.date_to, width=13).pack(side="left", padx=(6, 10))
        ttk.Label(controls, text="Вид отчёта", style="Form.TLabel").pack(side="left", padx=(8, 0))
        self.report_var = tk.StringVar(value=list(REPORT_TYPES)[0])
        report_box = ttk.Combobox(controls, textvariable=self.report_var, state="readonly",
                                  width=40, values=list(REPORT_TYPES))
        report_box.pack(side="left", padx=(6, 10))
        ttk.Button(controls, text="Сформировать", style="Accent.TButton",
                   command=self.generate).pack(side="left")

        self.status_var = tk.StringVar(value="Формат дат: ГГГГ-ММ-ДД")
        ttk.Label(self, textvariable=self.status_var, style="Status.TLabel").pack(
            anchor="w", pady=(0, 8))

        self.result_frame = ttk.Frame(self, style="Page.TFrame")
        self.result_frame.pack(fill="both", expand=True)

        footer = ttk.Frame(self, style="Page.TFrame")
        footer.pack(fill="x", pady=(10, 0))
        ttk.Button(footer, text="Экспорт в Excel", style="Accent.TButton",
                   command=self.export_excel).pack(side="left")
        ttk.Button(footer, text="Экспорт в CSV", style="Secondary.TButton",
                   command=self.export_csv).pack(side="left", padx=(8, 0))

    def _show_placeholder(self):
        for child in self.result_frame.winfo_children():
            child.destroy()
        box = tk.Frame(self.result_frame, bg="white", highlightbackground="#DCE3EC",
                       highlightthickness=1)
        box.pack(fill="both", expand=True)
        tk.Label(box, text="Выберите период и вид отчёта, затем нажмите «Сформировать».",
                 bg="white", fg="#6B7A8C", font=("Segoe UI", 11)).pack(expand=True)

    def _validate_period(self):
        try:
            start = parse_date(self.date_from.get())
            end = parse_date(self.date_to.get())
        except ValueError as exc:
            messagebox.showwarning("Проверка периода", str(exc), parent=self.winfo_toplevel())
            return None
        if start > end:
            messagebox.showwarning("Проверка периода",
                                   "Дата начала периода не может быть позже даты окончания.",
                                   parent=self.winfo_toplevel())
            return None
        return start, end

    def generate(self):
        period = self._validate_period()
        if period is None:
            return
        start, end = period
        kind = REPORT_TYPES[self.report_var.get()]
        if kind == "requests":
            report = self.db.report_requests(start.isoformat(), end.isoformat())
        elif kind == "fleet":
            report = self.db.report_fleet(start.isoformat(), end.isoformat())
        else:
            report = self.db.report_rejections(start.isoformat(), end.isoformat())
        self.current_report = report
        self.period_text = f"Период: {format_date(start)} - {format_date(end)}"

        for child in self.result_frame.winfo_children():
            child.destroy()
        widths = {
            2: (560, 260),
            3: (540, 130, 110),
            8: (220, 180, 70, 70, 90, 110, 100, 100),
        }.get(len(report["headers"]), (140,) * len(report["headers"]))
        box, self.tree = make_tree(self.result_frame, [f"c{i}" for i in range(len(report["headers"]))],
                                   report["headers"], widths, height=12)
        box.pack(fill="both", expand=True)
        for row in report["rows"]:
            self.tree.insert("", "end", values=row)
        self.status_var.set(f"{self.period_text} | строк: {len(report['rows'])}")

    def _export(self, excel):
        if not self.current_report:
            messagebox.showwarning("Экспорт", "Сначала сформируйте отчёт.",
                                   parent=self.winfo_toplevel())
            return
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        extension = ".xlsx" if excel else ".csv"
        suffix = "excel" if excel else "csv"
        path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            initialdir=str(EXPORT_DIR),
            initialfile=f"report_{suffix}_{date.today().isoformat()}{extension}",
            defaultextension=extension,
            filetypes=[("Excel", "*.xlsx")] if excel else [("CSV", "*.csv")],
        )
        if not path:
            return
        try:
            if excel:
                export_to_excel(path, self.current_report["title"],
                                self.current_report["headers"],
                                self.current_report["rows"], self.period_text)
            else:
                export_to_csv(path, self.current_report["headers"],
                              self.current_report["rows"])
        except OSError as exc:
            messagebox.showerror("Экспорт", f"Не удалось сохранить файл: {exc}",
                                 parent=self.winfo_toplevel())
            return
        messagebox.showinfo("Экспорт", f"Файл сохранён:\n{Path(path)}",
                            parent=self.winfo_toplevel())

    def export_excel(self):
        self._export(True)

    def export_csv(self):
        self._export(False)
