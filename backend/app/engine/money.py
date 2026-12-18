from decimal import Decimal, ROUND_HALF_UP


PAISE = Decimal("0.01")


def round_decimal(value: Decimal) -> Decimal:
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def ratio_to_paise(amount_paise: int, ratio: Decimal) -> int:
    return int((Decimal(amount_paise) * ratio).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def percentage_to_paise(amount_paise: int, percentage: Decimal) -> int:
    return int((Decimal(amount_paise) * percentage / Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

