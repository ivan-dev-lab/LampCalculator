"""Настольный русскоязычный интерфейс Tkinter (без сторонних библиотек)."""

import tkinter as tk
from tkinter import messagebox, ttk

from .formatting import fmt, rubles, unit
from .models import ComparisonResult, LampResult, calculate_lamp, compare_lamps
from .validation import InputValidationError, parse_conditions, parse_lamp


COLORS = {
    "bg": "#F2F5F9",
    "paper": "#FFFFFF",
    "navy": "#172B48",
    "ink": "#1F2D42",
    "muted": "#64748B",
    "border": "#DDE5ED",
    "teal": "#147C8F",
    "teal_hover": "#0D6879",
    "light_teal": "#E8F5F5",
    "danger": "#A53636",
    "light_danger": "#FFF0EE",
    "warning": "#81581D",
}

LAMP_FIELDS = (
    ("name", "Наименование", ""),
    ("power", "Мощность", "Вт"),
    ("voltage", "Напряжение", "В"),
    ("pf", "Коэффициент мощности", "PF"),
    ("efficacy", "Световая отдача", "лм/Вт"),
    ("price", "Цена приобретения", "₽"),
)

EXAMPLE = {
    "old": {"name": "Лампа накаливания", "power": "60", "voltage": "230", "pf": "1", "efficacy": "12", "price": ""},
    "new": {"name": "Светодиодная лампа", "power": "9", "voltage": "230", "pf": "0,9", "efficacy": "80", "price": "180"},
    "conditions": {"hours": "5", "days": "30", "tariff": "6"},
}


class LampCalculatorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Калькулятор параметров лампы — ТРПО")
        self.geometry("1110x830")
        self.minsize(860, 620)
        self.configure(bg=COLORS["bg"])
        self._building = True
        self._has_results = False
        self.mode = tk.StringVar(value="single")
        self.fields: dict[str, tk.StringVar] = {}
        self.entries: dict[str, tk.Entry] = {}
        self._setup_style()
        self._make_header()
        self._make_toolbar()
        self._make_scroll_content()
        self._make_input_cards()
        self._make_conditions()
        self._make_calculate_bar()
        self._make_result_card()
        self._set_default_values()
        self._building = False
        self._update_mode()
        self._show_placeholder()
        self.bind("<Return>", self._on_return)

    def _setup_style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("App.Vertical.TScrollbar", troughcolor=COLORS["bg"],
                        background="#B8C7D6", arrowcolor=COLORS["ink"], bordercolor=COLORS["bg"])
        style.configure("Results.Treeview", font=("Segoe UI", 10), rowheight=34,
                        foreground=COLORS["ink"], background=COLORS["paper"],
                        fieldbackground=COLORS["paper"], borderwidth=0)
        style.configure("Results.Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background="#E8EEF4", foreground=COLORS["navy"],
                        relief="flat", padding=(8, 10))
        style.map("Results.Treeview", background=[("selected", "#C9E8EA")],
                  foreground=[("selected", COLORS["ink"])])

    def _label(self, parent: tk.Misc, text: str, *, size: int = 10,
               color: str | None = None, bold: bool = False, bg: str | None = None,
               **kwargs: object) -> tk.Label:
        return tk.Label(parent, text=text, fg=color or COLORS["ink"],
                        bg=bg or COLORS["paper"],
                        font=("Segoe UI", size, "bold" if bold else "normal"),
                        **kwargs)

    def _make_header(self) -> None:
        header = tk.Frame(self, bg=COLORS["navy"], padx=33, pady=20)
        header.pack(fill="x")
        self._label(header, "КАЛЬКУЛЯТОР ПАРАМЕТРОВ ЛАМПЫ", size=19, bold=True,
                    color="white", bg=COLORS["navy"]).pack(anchor="w")
        self._label(header, "Электрические характеристики  ·  Энергопотребление  ·  Сравнение и окупаемость",
                    size=10, color="#BED1E2", bg=COLORS["navy"]).pack(anchor="w", pady=(5, 0))

    def _make_toolbar(self) -> None:
        toolbar = tk.Frame(self, bg=COLORS["bg"], padx=30, pady=13)
        toolbar.pack(fill="x")
        self._label(toolbar, "Режим:", bg=COLORS["bg"], bold=True).pack(side="left", padx=(0, 13))
        for caption, value in (("Одна лампа", "single"), ("Сравнение двух", "compare")):
            rb = tk.Radiobutton(toolbar, text=caption, variable=self.mode, value=value,
                                command=self._update_mode, bg=COLORS["bg"],
                                fg=COLORS["ink"], selectcolor=COLORS["paper"],
                                activebackground=COLORS["bg"], activeforeground=COLORS["navy"],
                                font=("Segoe UI", 10), cursor="hand2",
                                highlightthickness=0, bd=0)
            rb.pack(side="left", padx=(0, 18))
        self._button(toolbar, "Очистить", self.clear_fields, filled=False).pack(side="right", padx=(9, 0))
        self._button(toolbar, "Контрольный пример", self.load_example, filled=False).pack(side="right")

    def _button(self, parent: tk.Misc, title: str, command: object, *, filled: bool = True) -> tk.Button:
        bg = COLORS["teal"] if filled else COLORS["paper"]
        fg = "white" if filled else COLORS["navy"]
        hovered = COLORS["teal_hover"] if filled else "#E8EFF5"
        button = tk.Button(parent, text=title, command=command, bg=bg, fg=fg,
                           activebackground=hovered, activeforeground=fg,
                           font=("Segoe UI", 10, "bold"), bd=0,
                           padx=17, pady=9, cursor="hand2", highlightthickness=0)
        button.bind("<Enter>", lambda _event: button.configure(bg=hovered))
        button.bind("<Leave>", lambda _event: button.configure(bg=bg))
        return button

    def _make_scroll_content(self) -> None:
        outer = tk.Frame(self, bg=COLORS["bg"])
        outer.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(outer, bg=COLORS["bg"], highlightthickness=0, bd=0)
        scroller = ttk.Scrollbar(outer, orient="vertical", command=self.canvas.yview,
                                 style="App.Vertical.TScrollbar")
        self.canvas.configure(yscrollcommand=scroller.set)
        scroller.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.content = tk.Frame(self.canvas, bg=COLORS["bg"], padx=30, pady=6)
        self._canvas_window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.content.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", self._resize_scroll_content)
        # Колесо прокручивает страницу только когда курсор находится над её содержимым.
        self.canvas.bind_all("<MouseWheel>", self._mousewheel)
        self.canvas.bind_all("<Button-4>", lambda _event: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind_all("<Button-5>", lambda _event: self.canvas.yview_scroll(1, "units"))

    def _resize_scroll_content(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._canvas_window, width=event.width)

    def _mousewheel(self, event: tk.Event) -> None:
        pointer = self.winfo_containing(event.x_root, event.y_root)
        if pointer is not None and (pointer is self.canvas or self._is_descendant(pointer, self.content)):
            self.canvas.yview_scroll(-int(event.delta / 120) or (-1 if event.delta > 0 else 1), "units")

    @staticmethod
    def _is_descendant(widget: tk.Misc, parent: tk.Misc) -> bool:
        while widget is not None:
            if widget is parent:
                return True
            widget = widget.master
        return False

    def _card(self, parent: tk.Misc, *, padx: int = 21, pady: int = 19) -> tk.Frame:
        return tk.Frame(parent, bg=COLORS["paper"], padx=padx, pady=pady,
                        highlightbackground=COLORS["border"], highlightthickness=1)

    def _make_input_cards(self) -> None:
        self.form_grid = tk.Frame(self.content, bg=COLORS["bg"])
        self.form_grid.pack(fill="x")
        self.form_grid.grid_columnconfigure(0, weight=1, uniform="lamps")
        self.form_grid.grid_columnconfigure(1, weight=1, uniform="lamps")
        self.old_card = self._lamp_card("old", "01", "Исходная лампа")
        self.old_card.grid(row=0, column=0, sticky="nsew", padx=(0, 9))
        self.new_card = self._lamp_card("new", "02", "Новая лампа")
        self.new_card.grid(row=0, column=1, sticky="nsew", padx=(9, 0))

    def _lamp_card(self, prefix: str, ordinal: str, heading: str) -> tk.Frame:
        card = self._card(self.form_grid)
        self._label(card, ordinal + "   " + heading, size=13, bold=True,
                    color=COLORS["navy"]).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 5))
        self._label(card, "Параметры источника света", color=COLORS["muted"],
                    size=9).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 13))
        card.grid_columnconfigure(1, weight=1)
        for row, (key, caption, suffix) in enumerate(LAMP_FIELDS, start=2):
            self._input_row(card, f"{prefix}.{key}", caption, suffix, row)
        self._label(card, "Цена необязательна; для окупаемости нужна цена новой лампы.",
                    size=9, color=COLORS["muted"], wraplength=305,
                    justify="left").grid(row=8, column=0, columnspan=3, sticky="w", pady=(8, 0))
        return card

    def _input_row(self, parent: tk.Frame, key: str, caption: str,
                   suffix: str, row: int) -> None:
        self._label(parent, caption, size=10, anchor="w").grid(row=row, column=0, sticky="w", pady=5, padx=(0, 10))
        variable = tk.StringVar()
        self.fields[key] = variable
        entry = tk.Entry(parent, textvariable=variable, bg="#F9FBFD", fg=COLORS["ink"],
                         insertbackground=COLORS["ink"], font=("Segoe UI", 10),
                         relief="flat", highlightthickness=1,
                         highlightbackground=COLORS["border"],
                         highlightcolor=COLORS["teal"], bd=6)
        entry.grid(row=row, column=1, sticky="ew", pady=5)
        self.entries[key] = entry
        self._label(parent, suffix, size=9, color=COLORS["muted"],
                    width=7, anchor="w").grid(row=row, column=2, sticky="w", padx=(8, 0))
        variable.trace_add("write", lambda *_args, _key=key: self._inputs_changed(_key))

    def _make_conditions(self) -> None:
        card = self._card(self.content)
        card.pack(fill="x", pady=(17, 0))
        self._label(card, "03   Условия эксплуатации", size=13, bold=True,
                    color=COLORS["navy"]).pack(anchor="w", pady=(0, 12))
        row = tk.Frame(card, bg=COLORS["paper"])
        row.pack(fill="x")
        for col, (key, caption, suffix) in enumerate((
            ("hours", "Время работы в сутки", "ч"),
            ("days", "Период эксплуатации", "дней"),
            ("tariff", "Тариф на электроэнергию", "₽/кВт·ч"),
        )):
            cell = tk.Frame(row, bg=COLORS["paper"])
            cell.grid(row=0, column=col, sticky="ew", padx=(0, 17) if col < 2 else (0, 0))
            row.grid_columnconfigure(col, weight=1, uniform="conditions")
            self._label(cell, caption, size=10).pack(anchor="w", pady=(0, 6))
            inner = tk.Frame(cell, bg=COLORS["paper"])
            inner.pack(fill="x")
            variable = tk.StringVar()
            self.fields[key] = variable
            entry = tk.Entry(inner, textvariable=variable, bg="#F9FBFD", fg=COLORS["ink"],
                             insertbackground=COLORS["ink"], font=("Segoe UI", 10),
                             relief="flat", highlightthickness=1, highlightbackground=COLORS["border"],
                             highlightcolor=COLORS["teal"], bd=6)
            entry.pack(side="left", fill="x", expand=True)
            self.entries[key] = entry
            self._label(inner, suffix, size=9, color=COLORS["muted"]).pack(side="left", padx=(8, 0))
            variable.trace_add("write", lambda *_args, _key=key: self._inputs_changed(_key))

    def _make_calculate_bar(self) -> None:
        bar = tk.Frame(self.content, bg=COLORS["bg"])
        bar.pack(fill="x", pady=15)
        self._button(bar, "Рассчитать", self.calculate, filled=True).pack(side="left")
        self.status_label = self._label(bar, "Введите параметры и нажмите «Рассчитать».",
                                        color=COLORS["muted"], bg=COLORS["bg"],
                                        wraplength=670, justify="left")
        self.status_label.pack(side="left", padx=(18, 0))

    def _make_result_card(self) -> None:
        card = self._card(self.content, padx=22, pady=20)
        card.pack(fill="x", pady=(0, 20))
        self._label(card, "РЕЗУЛЬТАТЫ РАСЧЁТА", size=12, bold=True,
                    color=COLORS["navy"]).pack(anchor="w", pady=(0, 14))
        self.result_body = tk.Frame(card, bg=COLORS["paper"])
        self.result_body.pack(fill="x")

    def _set_default_values(self) -> None:
        # Значения служат демонстрацией и могут редактироваться пользователем.
        for prefix, values in EXAMPLE.items():
            for field, value in values.items():
                key = field if prefix == "conditions" else f"{prefix}.{field}"
                self.fields[key].set(value)

    def _inputs_changed(self, key: str) -> None:
        if self._building:
            return
        self.entries[key].configure(highlightbackground=COLORS["border"])
        if self._has_results:
            self._has_results = False
            self._show_placeholder("Исходные данные изменены. Выполните расчёт повторно.")
            self._set_status("Данные изменены — требуется новый расчёт.")

    def _update_mode(self) -> None:
        if self.mode.get() == "compare":
            self.old_card.grid_configure(columnspan=1, padx=(0, 9))
            self.new_card.grid()
        else:
            self.new_card.grid_remove()
            self.old_card.grid_configure(columnspan=2, padx=(0, 0))
        self._has_results = False
        self._show_placeholder()
        self._set_status("Введите параметры и нажмите «Рассчитать».")

    def _set_status(self, text: str, *, error: bool = False) -> None:
        self.status_label.configure(text=text, fg=COLORS["danger"] if error else COLORS["muted"])

    def _clear_results(self) -> None:
        for child in self.result_body.winfo_children():
            child.destroy()

    def _show_placeholder(self, caption: str = "Здесь появятся рассчитанные значения.") -> None:
        self._clear_results()
        self._label(self.result_body, caption, size=11, color=COLORS["muted"],
                    pady=20).pack(anchor="w")

    def _read_lamp(self, prefix: str, default_name: str):
        raw = {name: self.fields[f"{prefix}.{name}"].get() for name, _, _ in LAMP_FIELDS}
        return parse_lamp(raw, prefix, default_name)

    def calculate(self) -> None:
        """Проводит валидацию и расчёт; при ошибке старые результаты не остаются на экране."""
        self._has_results = False
        self._show_placeholder("Проверка введённых данных…")
        try:
            old = self._read_lamp("old", "Исходная лампа")
            conditions = parse_conditions({k: self.fields[k].get() for k in ("hours", "days", "tariff")})
            if self.mode.get() == "compare":
                new = self._read_lamp("new", "Новая лампа")
                result = compare_lamps(old, new, conditions)
                self._render_comparison(result)
            else:
                result = calculate_lamp(old, conditions)
                self._render_single(result)
        except InputValidationError as exc:
            self._show_placeholder("Исправьте указанное поле и выполните расчёт повторно.")
            self._set_status(str(exc), error=True)
            if exc.field in self.entries:
                widget = self.entries[exc.field]
                widget.configure(highlightbackground=COLORS["danger"])
                widget.focus_set()
                widget.selection_range(0, tk.END)
            messagebox.showerror("Ошибка ввода", str(exc), parent=self)
            return
        except (ValueError, ArithmeticError) as exc:
            self._show_placeholder("Расчёт не выполнен. Проверьте введённые данные.")
            self._set_status(f"Ошибка вычислений: {exc}", error=True)
            messagebox.showerror("Ошибка вычислений", str(exc), parent=self)
            return
        self._has_results = True
        self._set_status("Расчёт выполнен. Все суммы округлены только для отображения.")
        self.after_idle(self._scroll_to_results)

    def _scroll_to_results(self) -> None:
        self.update_idletasks()
        total_height = self.canvas.bbox("all")
        if total_height and total_height[3] > self.canvas.winfo_height():
            self.canvas.yview_moveto(1.0)

    def _render_single(self, result: LampResult) -> None:
        self._clear_results()
        self._label(self.result_body, result.lamp.name, size=13, bold=True,
                    color=COLORS["navy"]).pack(anchor="w", pady=(0, 11))
        metrics = (
            ("Потребляемый ток", unit(result.current_a, "А", decimals=4)),
            ("Световой поток", unit(result.flux_lm, "лм", decimals=2)),
            ("Энергопотребление", unit(result.energy_kwh, "кВт·ч", decimals=6)),
            ("Расходы на электроэнергию", rubles(result.electricity_cost_rub)),
        )
        grid = tk.Frame(self.result_body, bg=COLORS["paper"])
        grid.pack(fill="x")
        for i, (caption, value) in enumerate(metrics):
            panel = tk.Frame(grid, bg=COLORS["light_teal"], padx=14, pady=12)
            panel.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 9) if i % 2 == 0 else (9, 0), pady=7)
            grid.grid_columnconfigure(i % 2, weight=1, uniform="values")
            self._label(panel, caption, size=9, color=COLORS["muted"],
                        bg=COLORS["light_teal"]).pack(anchor="w")
            self._label(panel, value, size=16, bold=True, color=COLORS["navy"],
                        bg=COLORS["light_teal"], anchor="w").pack(anchor="w", pady=(4, 0))
        self._note(self.result_body, "Расходы включают только стоимость электроэнергии; обслуживание и ремонт не учитываются.")

    def _render_comparison(self, result: ComparisonResult) -> None:
        self._clear_results()
        self._label(self.result_body, f"Исходная: {result.old.lamp.name}     |     Новая: {result.new.lamp.name}",
                    size=10, color=COLORS["muted"], wraplength=680, justify="left").pack(anchor="w", pady=(0, 10))
        columns = ("metric", "old", "new", "change")
        table = ttk.Treeview(self.result_body, columns=columns, show="headings", height=6,
                             style="Results.Treeview", selectmode="none")
        labels = ("Показатель", "Исходная", "Новая", "Изменение (новая − старая)")
        widths = (175, 130, 130, 205)
        for column, label, width in zip(columns, labels, widths):
            table.heading(column, text=label)
            table.column(column, minwidth=125, width=width, stretch=True,
                         anchor="w" if column == "metric" else "center")
        items = (
            ("Мощность", result.old.lamp.power_w, result.new.lamp.power_w, "Вт", 4),
            ("Потребляемый ток", result.old.current_a, result.new.current_a, "А", 4),
            ("Световой поток", result.old.flux_lm, result.new.flux_lm, "лм", 2),
            ("Световая отдача", result.old.lamp.efficacy_lm_w, result.new.lamp.efficacy_lm_w, "лм/Вт", 2),
            ("Энергопотребление", result.old.energy_kwh, result.new.energy_kwh, "кВт·ч", 6),
            ("Расходы на электричество", result.old.electricity_cost_rub, result.new.electricity_cost_rub, "₽", 2),
        )
        for label, old, new, suffix, decimals in items:
            if suffix == "₽":
                values = (label, rubles(old), rubles(new), rubles(new - old, plus=True))
            else:
                values = (label, unit(old, suffix, decimals=decimals),
                          unit(new, suffix, decimals=decimals),
                          unit(new - old, suffix, decimals=decimals, plus=True))
            table.insert("", "end", values=values)
        table.pack(fill="x")
        horizontal = ttk.Scrollbar(self.result_body, orient="horizontal", command=table.xview)
        horizontal.pack(fill="x", pady=(0, 4))
        table.configure(xscrollcommand=horizontal.set)

        self._label(self.result_body, "ЭКОНОМИЧЕСКИЙ ЭФФЕКТ ЗАМЕНЫ", size=11,
                    color=COLORS["navy"], bold=True).pack(anchor="w", pady=(20, 7))
        grid = tk.Frame(self.result_body, bg=COLORS["paper"])
        grid.pack(fill="x")
        if result.payback_full_days is not None:
            payback = f"{result.payback_full_days:,}".replace(",", "\u202f") + " дней"
            if result.payback_full_days == 0:
                payback = "0 дней (без затрат)"
            payback_detail = f"Точное значение: ≈ {fmt(result.payback_exact_days, 2)} суток"
        elif result.daily_savings_rub <= 0:
            payback = "Не окупается"
            payback_detail = "Нет положительной экономии на электроэнергии."
        else:
            payback = "Не рассчитана"
            payback_detail = "Для срока окупаемости укажите цену новой лампы."
        summaries = (
            ("Экономия энергии за период", unit(result.energy_saved_kwh, "кВт·ч", decimals=6)),
            ("Экономия денег за период", rubles(result.money_saved_rub)),
            ("Экономия денег за сутки", rubles(result.daily_savings_rub)),
            ("Окупаемость замены", payback),
        )
        for i, (caption, value) in enumerate(summaries):
            panel = tk.Frame(grid, bg=COLORS["light_teal"], padx=14, pady=12)
            panel.grid(row=i // 2, column=i % 2, sticky="nsew", padx=(0, 9) if i % 2 == 0 else (9, 0), pady=6)
            grid.grid_columnconfigure(i % 2, weight=1, uniform="values")
            self._label(panel, caption, size=9, color=COLORS["muted"],
                        bg=COLORS["light_teal"]).pack(anchor="w")
            self._label(panel, value, size=15, bold=True, color=COLORS["navy"],
                        bg=COLORS["light_teal"]).pack(anchor="w", pady=(4, 0))
            if i == 3:
                self._label(panel, payback_detail, size=9, color=COLORS["muted"],
                            bg=COLORS["light_teal"]).pack(anchor="w", pady=(4, 0))

        if result.flux_change_lm < 0:
            self._note(self.result_body,
                       f"Световой поток новой лампы ниже на {unit(-result.flux_change_lm, 'лм', decimals=2)}. "
                       "Снижение энергопотребления не означает равноценности освещения.", warn=True)
        elif result.flux_change_lm > 0:
            self._note(self.result_body,
                       f"Световой поток новой лампы выше на {unit(result.flux_change_lm, 'лм', decimals=2)}. "
                       "Другие характеристики качества освещения здесь не оцениваются.")
        else:
            self._note(self.result_body,
                       "Световые потоки совпадают; это не гарантирует одинакового качества освещения.")
        self._note(self.result_body,
                   "Положительная экономия означает снижение расходов. Расчёт окупаемости не учитывает "
                   "ремонт, ресурс ламп, изменение тарифов и дисконтирование.")

    def _note(self, parent: tk.Misc, text: str, *, warn: bool = False) -> None:
        bg = COLORS["light_danger"] if warn else COLORS["paper"]
        fg = COLORS["danger"] if warn else COLORS["muted"]
        note = tk.Frame(parent, bg=bg, padx=10 if warn else 0, pady=8)
        note.pack(fill="x", pady=(8, 0))
        self._label(note, text, size=9, color=fg, bg=bg,
                    justify="left", wraplength=680).pack(anchor="w")

    def clear_fields(self) -> None:
        self._building = True
        try:
            for variable in self.fields.values():
                variable.set("")
        finally:
            self._building = False
        for entry in self.entries.values():
            entry.configure(highlightbackground=COLORS["border"])
        self._has_results = False
        self._show_placeholder()
        self._set_status("Поля очищены. Введите новые данные.")
        self.canvas.yview_moveto(0)

    def load_example(self) -> None:
        self._building = True
        try:
            self._set_default_values()
            self.mode.set("compare")
        finally:
            self._building = False
        self._update_mode()
        for entry in self.entries.values():
            entry.configure(highlightbackground=COLORS["border"])
        self.calculate()

    def _on_return(self, _event: tk.Event) -> None:
        self.calculate()
