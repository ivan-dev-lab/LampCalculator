"""Предметные модели и расчёты, не зависящие от графического интерфейса."""

from dataclasses import dataclass
from decimal import Decimal, localcontext


@dataclass(frozen=True)
class Lamp:
    name: str
    power_w: Decimal
    voltage_v: Decimal
    power_factor: Decimal
    efficacy_lm_w: Decimal
    purchase_price_rub: Decimal | None = None


@dataclass(frozen=True)
class Conditions:
    hours_per_day: Decimal
    days: int
    tariff_rub_kwh: Decimal


@dataclass(frozen=True)
class LampResult:
    lamp: Lamp
    current_a: Decimal
    flux_lm: Decimal
    energy_kwh: Decimal
    electricity_cost_rub: Decimal


@dataclass(frozen=True)
class ComparisonResult:
    old: LampResult
    new: LampResult
    energy_saved_kwh: Decimal
    money_saved_rub: Decimal
    daily_savings_rub: Decimal
    flux_change_lm: Decimal
    payback_exact_days: Decimal | None
    payback_full_days: int | None


def _valid_number(value: Decimal, minimum: Decimal, *, zero_allowed: bool = False) -> bool:
    return (
        isinstance(value, Decimal)
        and value.is_finite()
        and (value >= minimum if zero_allowed else value > minimum)
    )


def _validate_inputs(lamp: Lamp, conditions: Conditions) -> None:
    """Защита расчётных функций при вызове напрямую, минуя GUI."""
    for value, label in (
        (lamp.power_w, "Мощность"),
        (lamp.voltage_v, "Напряжение"),
        (lamp.power_factor, "Коэффициент мощности"),
        (lamp.efficacy_lm_w, "Световая отдача"),
    ):
        if not _valid_number(value, Decimal(0)):
            raise ValueError(f"{label}: требуется положительное конечное число.")
    if lamp.power_factor > 1:
        raise ValueError("Коэффициент мощности должен быть не больше 1.")
    if lamp.purchase_price_rub is not None and not _valid_number(
        lamp.purchase_price_rub, Decimal(0), zero_allowed=True
    ):
        raise ValueError("Цена лампы должна быть неотрицательной.")
    if not _valid_number(conditions.hours_per_day, Decimal(0), zero_allowed=True) or conditions.hours_per_day > 24:
        raise ValueError("Часов в сутки должно быть от 0 до 24.")
    if type(conditions.days) is not int or conditions.days <= 0:
        raise ValueError("Количество дней должно быть целым положительным числом.")
    if not _valid_number(conditions.tariff_rub_kwh, Decimal(0), zero_allowed=True):
        raise ValueError("Тариф должен быть неотрицательным.")


def calculate_lamp(lamp: Lamp, conditions: Conditions) -> LampResult:
    """Однофазная сеть: I=P/(U*PF), Φ=P*η, E=P*h*d/1000, C=E*T."""
    _validate_inputs(lamp, conditions)
    with localcontext() as ctx:
        ctx.prec = 128  # промежуточные значения не округляются до точности отображения
        current = lamp.power_w / (lamp.voltage_v * lamp.power_factor)
        flux = lamp.power_w * lamp.efficacy_lm_w
        energy = lamp.power_w * conditions.hours_per_day * conditions.days / Decimal(1000)
        cost = energy * conditions.tariff_rub_kwh
    return LampResult(lamp, current, flux, energy, cost)


def compare_lamps(old_lamp: Lamp, new_lamp: Lamp, conditions: Conditions) -> ComparisonResult:
    """Первую лампу считаем установленной, вторую — предлагаемой для замены.

    Стоимость старой лампы не включается в затраты на замену (ТЗ, ФТ-12).
    Отсутствующая цена новой лампы не блокирует остальные вычисления.
    """
    old = calculate_lamp(old_lamp, conditions)
    new = calculate_lamp(new_lamp, conditions)

    with localcontext() as ctx:
        ctx.prec = 128
        energy_saved = old.energy_kwh - new.energy_kwh
        money_saved = old.electricity_cost_rub - new.electricity_cost_rub
        daily_savings = (
            (old_lamp.power_w - new_lamp.power_w)
            * conditions.hours_per_day
            * conditions.tariff_rub_kwh
            / Decimal(1000)
        )
        flux_change = new.flux_lm - old.flux_lm
        exact_days = None
        full_days = None
        if daily_savings > 0 and new_lamp.purchase_price_rub is not None:
            exact_days = new_lamp.purchase_price_rub / daily_savings
            full_days = int(exact_days.to_integral_value(rounding="ROUND_CEILING"))

    return ComparisonResult(
        old, new, energy_saved, money_saved, daily_savings,
        flux_change, exact_days, full_days,
    )
