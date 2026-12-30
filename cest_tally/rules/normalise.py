"""Code converts printed values; the model only copies them as printed."""
from datetime import date
from decimal import Decimal, InvalidOperation


def parse_amount(printed: str) -> Decimal | None:
    """'1.234,56' -> Decimal('1234.56'); '0,482' -> Decimal('0.482'). None if unreadable."""
    s = printed.strip().replace("â‚¬", "").replace(" ", "")
    if not s:
        return None
    if "," in s and "." in s:
        # whichever comes last is the decimal separator
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def parse_date(printed: str) -> date | None:
    """Day-month-year only. '28/12/2026', '28-12-26', '28.12.2026'."""
    import re

    m = re.fullmatch(r"\s*(\d{1,2})[./-](\d{1,2})[./-](\d{2}|\d{4})\s*", printed)
    if not m:
        return None
    d, mo, y = int(m[1]), int(m[2]), int(m[3])
    if y < 100:
        y += 2000
    try:
        return date(y, mo, d)
    except ValueError:
        return None
