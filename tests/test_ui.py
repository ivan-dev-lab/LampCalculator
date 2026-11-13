"""GUI smoke-тесты (нужен дисплей; на Linux можно запускать через xvfb-run)."""

import tkinter as tk
import unittest
from unittest.mock import patch

from lampcalc.ui import LampCalculatorApp


class AppSmokeTests(unittest.TestCase):
    def setUp(self):
        try:
            self.app = LampCalculatorApp()
        except tk.TclError as error:
            self.skipTest(f"Графическая подсистема недоступна: {error}")
        self.app.withdraw()

    def tearDown(self):
        if getattr(self, "app", None):
            self.app.destroy()

    def _render_text(self, widget):
        parts = []
        try:
            text = widget.cget("text")
            if text:
                parts.append(str(text))
        except tk.TclError:
            pass
        if isinstance(widget, __import__("tkinter").ttk.Treeview):
            for row in widget.get_children():
                parts.extend(str(x) for x in widget.item(row, "values"))
        for child in widget.winfo_children():
            parts.append(self._render_text(child))
        return " ".join(parts)

    def test_single_mode_calculation(self):
        self.app.calculate()
        self.assertTrue(self.app._has_results)
        output = self._render_text(self.app.result_body)
        self.assertIn("0,2609 А", output)
        self.assertIn("54,00 ₽", output)
        self.assertIn("9 кВт·ч", output)

    def test_compare_mode_control_example(self):
        self.app.load_example()
        self.assertTrue(self.app._has_results)
        self.assertEqual(self.app.mode.get(), "compare")
        output = self._render_text(self.app.result_body)
        self.assertIn("118 дней", output)
        self.assertIn("45,90 ₽", output)
        self.assertIn("7,65 кВт·ч", output)

    def test_edit_clears_previous_results(self):
        self.app.calculate()
        self.assertTrue(self.app._has_results)
        self.app.fields["old.power"].set("50")
        self.assertFalse(self.app._has_results)
        self.assertNotIn("54,00 ₽", self._render_text(self.app.result_body))
        self.app.calculate()
        self.assertTrue(self.app._has_results)
        self.assertIn("45,00 ₽", self._render_text(self.app.result_body))

    def test_invalid_fields_show_error_without_crash(self):
        self.app.calculate()
        self.app.fields["old.voltage"].set("0")
        with patch("lampcalc.ui.messagebox.showerror") as popup:
            self.app.calculate()
        self.assertTrue(popup.called)
        self.assertFalse(self.app._has_results)
        self.assertIn("напряжение", self.app.status_label.cget("text"))
        self.assertNotIn("54,00 ₽", self._render_text(self.app.result_body))

    def test_missing_price_does_not_block_comparison(self):
        self.app.load_example()
        self.app.fields["new.price"].set("")
        self.app.calculate()
        self.assertTrue(self.app._has_results)
        self.assertIn("Не рассчитана", self._render_text(self.app.result_body))
        self.assertIn("45,90 ₽", self._render_text(self.app.result_body))

    def test_luminous_flux_drop_is_explicitly_flagged(self):
        self.app.load_example()
        self.app.fields["new.efficacy"].set("70")
        self.app.calculate()
        output = self._render_text(self.app.result_body)
        self.assertIn("Световой поток новой лампы ниже", output)
        self.assertIn("90 лм", output)
        self.assertIn("45,90 ₽", output)

    def test_higher_new_energy_cost_does_not_claim_payback(self):
        self.app.load_example()
        self.app.fields["new.power"].set("80")
        self.app.calculate()
        output = self._render_text(self.app.result_body)
        self.assertIn("Не окупается", output)
        self.assertIn("−18,00 ₽", output)

    def test_clear_really_clears_all_inputs(self):
        self.app.load_example()
        self.app.clear_fields()
        self.assertFalse(self.app._has_results)
        self.assertTrue(all(not v.get() for v in self.app.fields.values()))


if __name__ == "__main__":
    unittest.main()
