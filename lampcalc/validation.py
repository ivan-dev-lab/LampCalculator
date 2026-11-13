"""Интерпретация пользовательского ввода; все сообщения об ошибках — на русском."""

import re
from decimal import Decimal
from typing import Mapping

from .models import Conditions, Lamp


# Не более 30 цифр в одном поле: защита от случайных многомегабайтных строк.
# Формат допускает десятичные точки и запятые. Специальные значения и e-нотация
# сознательно не являются допустимым пользовательским вводом.
MAX_INPUT_DIGITS = 30
_NUMBER_PATTERN = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)\Z")
_DAYS_PATTERN = re.compile(r"\+?[0-9]+\Z")


class InputValidationError(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field = field


def parse_decimal(raw: str, field: str, caption: str, *,
                  positive: bool = False, max_value: Decimal | None = None) -> Decimal:
    text = raw.strip()
    if not text:
        raise InputValidationError(field, f"Поле «{caption}» не заполнено.")
    if not _NUMBER_PATTERN.fullmatch(text):
        raise InputValidationError(field, f"Поле «{caption}»: введите число (точка или запятая для дробной части).")
    if sum(c in "0123456789" for c in text) > MAX_INPUT_DIGITS:
        raise InputValidationError(field, f"Поле «{caption}»: число слишком длинное (максимум {MAX_INPUT_DIGITS} цифр).")
    value = Decimal(text.replace(",", "."))
    if not value.is_finite():
        raise InputValidationError(field, f"Поле «{caption}»: число должно быть конечным.")
    if positive and value <= 0:
        raise InputValidationError(field, f"Поле «{caption}»: значение должно быть больше нуля.")
    if not positive and value < 0:
        raise InputValidationError(field, f"Поле «{caption}»: значение не может быть отрицательным.")
    if max_value is not None and value > max_value:
        raise InputValidationError(field, f"Поле «{caption}»: значение не должно превышать {max_value}.")
    return value


def parse_days(raw: str, field: str = "days") -> int:
    text = raw.strip()
    if not text:
        raise InputValidationError(field, "Поле «Период эксплуатации, дни» не заполнено.")
    if not _DAYS_PATTERN.fullmatch(text):
        raise InputValidationError(field, "Период эксплуатации должен быть целым положительным числом дней.")
    if len(text.lstrip("+")) > MAX_INPUT_DIGITS:
        raise InputValidationError(field, "Период эксплуатации: слишком большое количество цифр.")
    days = int(text)
    if days <= 0:
        raise InputValidationError(field, "Период эксплуатации должен быть больше нуля.")
    return days


def parse_lamp(fields: Mapping[str, str], prefix: str, default_name: str) -> Lamp:
    key = lambda name: f"{prefix}.{name}"
    name = fields["name"].strip() or default_name
    if len(name) > 80:
        raise InputValidationError(key("name"), "Название лампы не должно превышать 80 символов.")
    return Lamp(
        name=name,
        power_w=parse_decimal(fields["power"], key("power"), f"{default_name}: мощность", positive=True),
        voltage_v=parse_decimal(fields["voltage"], key("voltage"), f"{default_name}: напряжение", positive=True),
        power_factor=parse_decimal(fields["pf"], key("pf"), f"{default_name}: коэффициент мощности", positive=True, max_value=Decimal(1)),
        efficacy_lm_w=parse_decimal(fields["efficacy"], key("efficacy"), f"{default_name}: световая отдача", positive=True),
        purchase_price_rub=(
            parse_decimal(fields["price"], key("price"), f"{default_name}: цена")
            if fields["price"].strip() else None
        ),
    )


def parse_conditions(fields: Mapping[str, str]) -> Conditions:
    return Conditions(
        hours_per_day=parse_decimal(fields["hours"], "hours", "Время работы в сутки", max_value=Decimal(24)),
        days=parse_days(fields["days"]),
        tariff_rub_kwh=parse_decimal(fields["tariff"], "tariff", "Тариф на электроэнергию"),
    )
