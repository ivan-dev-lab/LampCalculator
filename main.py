"""Точка входа настольного приложения."""

from lampcalc.ui import LampCalculatorApp


def main() -> None:
    app = LampCalculatorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
