"""Независимые контрольные расчёты и граничные случаи; запуск: python -m unittest discover -s tests -v."""

import unittest
from random import Random
from decimal import Decimal, localcontext
from fractions import Fraction

from lampcalc.formatting import fmt, rubles, unit
from lampcalc.models import Conditions, Lamp, calculate_lamp, compare_lamps
from lampcalc.validation import InputValidationError, parse_conditions, parse_days, parse_decimal, parse_lamp


D = Decimal


def old_lamp(**changes):
    values = dict(name="Накаливания", power_w=D("60"), voltage_v=D("230"),
                  power_factor=D("1"), efficacy_lm_w=D("12"), purchase_price_rub=None)
    values.update(changes)
    return Lamp(**values)


def new_lamp(**changes):
    values = dict(name="Светодиодная", power_w=D("9"), voltage_v=D("230"),
                  power_factor=D("0.9"), efficacy_lm_w=D("80"), purchase_price_rub=D("180"))
    values.update(changes)
    return Lamp(**values)


def conditions(**changes):
    values = dict(hours_per_day=D("5"), days=30, tariff_rub_kwh=D("6"))
    values.update(changes)
    return Conditions(**values)


class ReferenceTests(unittest.TestCase):
    def test_specification_reference_results(self):
        result = compare_lamps(old_lamp(), new_lamp(), conditions())
        self.assertEqual(fmt(result.old.current_a, 4), "0,2609")
        self.assertEqual(fmt(result.new.current_a, 4), "0,0435")
        self.assertEqual(result.old.flux_lm, D("720"))
        self.assertEqual(result.new.flux_lm, D("720"))
        self.assertEqual(result.old.energy_kwh, D("9"))
        self.assertEqual(result.new.energy_kwh, D("1.35"))
        self.assertEqual(result.old.electricity_cost_rub, D("54"))
        self.assertEqual(result.new.electricity_cost_rub, D("8.10"))
        self.assertEqual(result.energy_saved_kwh, D("7.65"))
        self.assertEqual(result.money_saved_rub, D("45.90"))
        self.assertEqual(result.daily_savings_rub, D("1.53"))
        self.assertEqual(result.payback_full_days, 118)
        self.assertAlmostEqual(float(result.payback_exact_days), 117.6470588235294)

    def test_reference_oracle_with_fractions(self):
        """Другой арифметический аппарат: рациональные дроби вместо Decimal."""
        a, b, c = old_lamp(), new_lamp(), conditions()
        as_fraction = lambda d: Fraction(str(d))
        baseline_current = as_fraction(a.power_w) / (as_fraction(a.voltage_v) * as_fraction(a.power_factor))
        alternative_current = as_fraction(b.power_w) / (as_fraction(b.voltage_v) * as_fraction(b.power_factor))
        energy_a = as_fraction(a.power_w) * as_fraction(c.hours_per_day) * c.days / 1000
        energy_b = as_fraction(b.power_w) * as_fraction(c.hours_per_day) * c.days / 1000
        daily = (energy_a - energy_b) * as_fraction(c.tariff_rub_kwh) / c.days
        payback = as_fraction(b.purchase_price_rub) / daily
        actual = compare_lamps(a, b, c)
        self.assertAlmostEqual(float(actual.old.current_a), float(baseline_current), places=13)
        self.assertAlmostEqual(float(actual.new.current_a), float(alternative_current), places=13)
        self.assertEqual(Fraction(str(actual.energy_saved_kwh)), energy_a - energy_b)
        self.assertEqual(Fraction(str(actual.daily_savings_rub)), daily)
        self.assertEqual(actual.payback_full_days, (payback.numerator + payback.denominator - 1) // payback.denominator)

    def test_single_mode_cost(self):
        result = calculate_lamp(old_lamp(), conditions())
        self.assertEqual(result.energy_kwh, D("9"))
        self.assertEqual(result.electricity_cost_rub, D("54"))

    def test_price_of_existing_lamp_does_not_change_payback(self):
        without = compare_lamps(old_lamp(), new_lamp(), conditions())
        with_price = compare_lamps(old_lamp(purchase_price_rub=D("100000")), new_lamp(), conditions())
        self.assertEqual(without.payback_exact_days, with_price.payback_exact_days)

    def test_price_not_required_for_energy_comparison(self):
        result = compare_lamps(old_lamp(), new_lamp(purchase_price_rub=None), conditions())
        self.assertEqual(result.money_saved_rub, D("45.90"))
        self.assertIsNone(result.payback_exact_days)
        self.assertIsNone(result.payback_full_days)

    def test_no_energy_savings_equal_power(self):
        result = compare_lamps(old_lamp(), new_lamp(power_w=D("60")), conditions())
        self.assertEqual(result.daily_savings_rub, 0)
        self.assertIsNone(result.payback_full_days)

    def test_negative_savings_more_expensive_new_lamp(self):
        result = compare_lamps(old_lamp(), new_lamp(power_w=D("80")), conditions())
        self.assertEqual(result.energy_saved_kwh, D("-3"))
        self.assertEqual(result.money_saved_rub, D("-18"))
        self.assertLess(result.daily_savings_rub, 0)
        self.assertIsNone(result.payback_full_days)

    def test_free_new_lamp_positive_savings(self):
        result = compare_lamps(old_lamp(), new_lamp(purchase_price_rub=D("0")), conditions())
        self.assertEqual(result.payback_exact_days, 0)
        self.assertEqual(result.payback_full_days, 0)

    def test_zero_hours(self):
        result = compare_lamps(old_lamp(), new_lamp(), conditions(hours_per_day=D("0")))
        self.assertEqual(result.old.energy_kwh, 0)
        self.assertEqual(result.money_saved_rub, 0)
        self.assertIsNone(result.payback_full_days)

    def test_zero_tariff(self):
        result = compare_lamps(old_lamp(), new_lamp(), conditions(tariff_rub_kwh=D("0")))
        self.assertEqual(result.old.electricity_cost_rub, 0)
        self.assertEqual(result.daily_savings_rub, 0)
        self.assertIsNone(result.payback_full_days)

    def test_payback_ceiling_at_integer_boundary(self):
        lamp = new_lamp(purchase_price_rub=D("153"))
        self.assertEqual(compare_lamps(old_lamp(), lamp, conditions()).payback_full_days, 100)
        lamp2 = new_lamp(purchase_price_rub=D("153.00001"))
        self.assertEqual(compare_lamps(old_lamp(), lamp2, conditions()).payback_full_days, 101)

    def test_same_input_same_output(self):
        self.assertEqual(compare_lamps(old_lamp(), new_lamp(), conditions()),
                         compare_lamps(old_lamp(), new_lamp(), conditions()))

    def test_change_hours_scales_energy(self):
        first = calculate_lamp(old_lamp(), conditions(hours_per_day=D("2.5")))
        second = calculate_lamp(old_lamp(), conditions(hours_per_day=D("5")))
        self.assertEqual(second.energy_kwh, first.energy_kwh * 2)

    def test_flux_difference_is_independent_of_energy_cost(self):
        result = compare_lamps(old_lamp(), new_lamp(efficacy_lm_w=D("70")), conditions())
        self.assertEqual(result.flux_change_lm, D("-90"))
        self.assertEqual(result.money_saved_rub, D("45.90"))

    def test_current_formula_uses_pf(self):
        one = calculate_lamp(new_lamp(power_factor=D("1")), conditions())
        half = calculate_lamp(new_lamp(power_factor=D("0.5")), conditions())
        # Деление даёт бесконечную дробь: сравниваем в заранее заданном допуске.
        self.assertLess(abs(half.current_a - 2 * one.current_a), D("1e-25"))

    def test_400_reproducible_cases_against_fraction_oracle(self):
        """Оракул: точные рациональные дроби + независимое округление дня вверх."""
        rng = Random(20261113)
        for case in range(400):
            p1 = D(rng.randrange(1, 80000)) / 100
            p2 = D(rng.randrange(1, 80000)) / 100
            h = D(rng.randrange(0, 241)) / 10
            days = rng.randrange(1, 731)
            tariff = D(rng.randrange(0, 2001)) / 100
            price = D(rng.randrange(0, 200001)) / 100
            operation = Conditions(h, days, tariff)
            result = compare_lamps(old_lamp(power_w=p1),
                                   new_lamp(power_w=p2, purchase_price_rub=price),
                                   operation)
            q = lambda value: Fraction(str(value))
            energy = (q(p1) - q(p2)) * q(h) * days / 1000
            saved = energy * q(tariff)
            daily = (q(p1) - q(p2)) * q(h) * q(tariff) / 1000
            with self.subTest(case=case):
                self.assertEqual(q(result.energy_saved_kwh), energy)
                self.assertEqual(q(result.money_saved_rub), saved)
                self.assertEqual(q(result.daily_savings_rub), daily)
                if daily > 0:
                    exact = q(price) / daily
                    expected_day = -(-exact.numerator // exact.denominator)
                    self.assertEqual(result.payback_full_days, expected_day)
                else:
                    self.assertIsNone(result.payback_full_days)

    def test_direct_model_guards_invalid_input(self):
        bad = [old_lamp(power_w=D("0")), old_lamp(voltage_v=D("0")),
               old_lamp(power_factor=D("1.1")), old_lamp(efficacy_lm_w=D("NaN"))]
        for value in bad:
            with self.subTest(value=value), self.assertRaises(ValueError):
                calculate_lamp(value, conditions())
        with self.assertRaises(ValueError):
            calculate_lamp(old_lamp(), conditions(days=0))
        with self.assertRaises(ValueError):
            calculate_lamp(old_lamp(), conditions(hours_per_day=D("25")))


class ValidationTests(unittest.TestCase):
    def test_decimal_comma_and_point(self):
        self.assertEqual(parse_decimal(" 0,9 ", "pf", "PF", positive=True), D("0.9"))
        self.assertEqual(parse_decimal(".25", "p", "P"), D("0.25"))
        self.assertEqual(parse_decimal(",25", "p", "P"), D("0.25"))
        self.assertEqual(parse_decimal("+12.", "p", "P"), D("12"))

    def test_empty_required_field(self):
        with self.assertRaises(InputValidationError) as caught:
            parse_decimal("   ", "power", "Мощность", positive=True)
        self.assertEqual(caught.exception.field, "power")
        self.assertIn("Мощность", str(caught.exception))

    def test_reject_invalid_numeric_strings(self):
        for value in ("NaN", "Infinity", "inf", "1e20", "1 000", "abc", "1,2,3", "-", "1.2.4", "0xFF", "٢"):
            with self.subTest(value=value), self.assertRaises(InputValidationError):
                parse_decimal(value, "x", "Число")

    def test_numeric_boundaries(self):
        for text in ("0", "-1", "-0.1"):
            with self.subTest(text=text), self.assertRaises(InputValidationError):
                parse_decimal(text, "p", "Мощность", positive=True)
        with self.assertRaises(InputValidationError):
            parse_decimal("1,01", "pf", "PF", positive=True, max_value=D(1))
        self.assertEqual(parse_decimal("24", "h", "Время", max_value=D(24)), 24)
        with self.assertRaises(InputValidationError):
            parse_decimal("24.0001", "h", "Время", max_value=D(24))
        with self.assertRaises(InputValidationError):
            parse_decimal("-0.1", "t", "Тариф")

    def test_very_large_values_are_rejected(self):
        with self.assertRaises(InputValidationError):
            parse_decimal("9" * 31, "x", "Число")
        with self.assertRaises(InputValidationError):
            parse_days("9" * 31)

    def test_days_must_be_positive_integer(self):
        for text in ("", "0", "-3", "2.5", "2,5", "abc", "1e3"):
            with self.subTest(text=text), self.assertRaises(InputValidationError):
                parse_days(text)
        self.assertEqual(parse_days("+30"), 30)

    def test_price_is_optional(self):
        data = {"name": "", "power": "60", "voltage": "230", "pf": "1",
                "efficacy": "12", "price": " "}
        lamp = parse_lamp(data, "old", "Исходная лампа")
        self.assertIsNone(lamp.purchase_price_rub)
        self.assertEqual(lamp.name, "Исходная лампа")

    def test_lamp_checks_each_field(self):
        data = {"name": "A", "power": "60", "voltage": "230", "pf": "1",
                "efficacy": "12", "price": "0"}
        self.assertEqual(parse_lamp(data, "old", "Лампа").purchase_price_rub, 0)
        for field, value in (("power", "0"), ("voltage", "0"),
                             ("pf", "1.1"), ("efficacy", "-5"), ("price", "-1")):
            with self.subTest(field=field), self.assertRaises(InputValidationError) as caught:
                parse_lamp({**data, field: value}, "old", "Лампа")
            self.assertEqual(caught.exception.field, "old." + field)

    def test_conditions_validation(self):
        self.assertEqual(parse_conditions({"hours": "0", "days": "1", "tariff": "0"}),
                         Conditions(D("0"), 1, D("0")))
        for field, value in (("hours", "25"), ("hours", "-1"),
                             ("days", "0"), ("days", "1,5"), ("tariff", "-1")):
            with self.subTest(field=field), self.assertRaises(InputValidationError) as caught:
                parse_conditions({**{"hours": "5", "days": "30", "tariff": "6"}, field: value})
            self.assertEqual(caught.exception.field, field)


class DisplayTests(unittest.TestCase):
    def test_money_round_half_up(self):
        self.assertEqual(rubles(D("1.005")), "1,01 ₽")
        self.assertEqual(rubles(D("1.004")), "1,00 ₽")
        self.assertEqual(rubles(D("-12.5"), plus=True), "−12,50 ₽")
        self.assertEqual(rubles(D("0.0001")), "0,00 ₽")

    def test_units_and_rounding(self):
        self.assertEqual(unit(D("0.260869565"), "А", decimals=4), "0,2609 А")
        self.assertEqual(unit(D("12.5"), "лм", decimals=2), "12,5 лм")
        self.assertEqual(unit(D("9"), "Вт", plus=True), "+9 Вт")

    def test_very_small_nonzero_not_hidden_as_zero(self):
        self.assertIn("E-", fmt(D("0.0000000001"), 6))
        self.assertEqual(fmt(D("0"), 6), "0")

    def test_large_numbers_formatted_without_exception(self):
        self.assertIn(" ", fmt(D("123456789.123456"), 4))
        self.assertTrue(fmt(D("9" * 70), 2).startswith("9"))


if __name__ == "__main__":
    unittest.main()
