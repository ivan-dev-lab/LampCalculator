"""Вывод чисел: десятичная запятая и округление только на этапе отображения."""

from decimal import Decimal, ROUND_HALF_UP, localcontext


def _group_integer(text: str) -> str:
    sign = ""
    if text.startswith("-"):
        sign, text = "−", text[1:]
    elif text.startswith("+"):
        sign, text = "+", text[1:]
    chunks = []
    while len(text) > 3:
        chunks.insert(0, text[-3:])
        text = text[:-3]
    chunks.insert(0, text)
    return sign + "\u202f".join(chunks)


def fmt(value: Decimal | int, decimals: int = 4, *, fixed: bool = False, plus: bool = False,
        scientific_for_tiny: bool = True) -> str:
    number = Decimal(value)
    with localcontext() as ctx:
        ctx.prec = max(128, number.adjusted() + decimals + 8)
        rounded = number.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    if scientific_for_tiny and number != 0 and rounded == 0:
        # Не показываем ненулевой результат как 0 из-за малого масштаба.
        text = f"{number:.3E}".replace(".", ",")
        return ("+" if plus and number > 0 else "") + text
    raw = format(rounded, f".{decimals}f")
    whole, _, fractional = raw.partition(".")
    if not fixed:
        fractional = fractional.rstrip("0")
    output = _group_integer(whole) + (("," + fractional) if fractional else "")
    if plus and number > 0:
        output = "+" + output
    return output


def rubles(value: Decimal, *, plus: bool = False) -> str:
    # Денежная сумма по ТЗ всегда строго с двумя десятичными знаками.
    return fmt(value, 2, fixed=True, plus=plus, scientific_for_tiny=False) + " ₽"


def unit(value: Decimal, unit_name: str, *, decimals: int = 4, plus: bool = False) -> str:
    return fmt(value, decimals, plus=plus) + " " + unit_name
