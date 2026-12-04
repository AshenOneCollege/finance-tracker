"""Turning money between what people type and what the database stores.

Every amount is stored as a whole number of pence (so £12.50 is 1250).
Decimals like 0.1 + 0.2 don't add up exactly in a computer, but whole
numbers always do, which is why banks store money this way too.
"""
from decimal import Decimal, InvalidOperation

MAX_PENCE = 100_000_000  # £1,000,000 – anything bigger is almost certainly a typo


def to_pence(text):
    """Turn something like '12.50' or '£1,200' into pence. Raises ValueError with a friendly message."""
    cleaned = str(text).strip().replace(",", "").lstrip("£$€").strip()
    if not cleaned:
        raise ValueError("Enter an amount.")

    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"'{text}' isn't a number.") from None

    if not value.is_finite():
        raise ValueError(f"'{text}' isn't a number.")
    if value.as_tuple().exponent < -2:
        raise ValueError("Amounts can only have two decimal places.")
    if value <= 0:
        raise ValueError("The amount has to be more than zero.")

    pence = int(value * 100)
    if pence > MAX_PENCE:
        raise ValueError("That amount is too large.")
    return pence


def format_money(pence, symbol="£"):
    """Turn pence back into something readable, like £1,250.00."""
    sign = "-" if pence < 0 else ""
    pounds, rest = divmod(abs(int(pence)), 100)
    return f"{sign}{symbol}{pounds:,}.{rest:02d}"


def pence_to_plain(pence):
    """Pence as a plain number for forms and CSV files, like 12.50."""
    pounds, rest = divmod(int(pence), 100)
    return f"{pounds}.{rest:02d}"
