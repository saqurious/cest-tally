"""Code converts printed values; the model only copies them as printed."""
import re
from datetime import date
from decimal import Decimal

from cest_tally.models.schema import Document, Source, Value

# First letters of Dutch, French and English month names, accents removed
MONTHS = {
    "jan": 1, "feb": 2, "fev": 2, "maa": 3, "mrt": 3, "mar": 3, "apr": 4, "avr": 4,
    "mei": 5, "mai": 5, "may": 5, "juin": 6, "jun": 6, "juil": 7, "jul": 7,
    "aug": 8, "aou": 8, "sep": 9, "okt": 10, "oct": 10, "nov": 11, "dec": 12,
}


def parse_amount(printed: str) -> Decimal | None:
    """'1.234,56' -> 1234.56, '1.234' -> 1234, '€ 7,99' -> 7.99, '1,50-' -> -1.50."""
    s = re.sub(r"€|EUR|\s", "", printed, flags=re.IGNORECASE).replace("−", "-")
    if s.endswith("-"):
        s = "-" + s[:-1]
    m = re.fullmatch(r"([+-]?)(\d+|\d{1,3}(?:[.,]\d{3})+)(?:[.,](\d{1,2}))?", s)
    if not m:
        return None
    sign, whole, decimals = m.groups()
    return Decimal(f"{sign}{re.sub('[.,]', '', whole)}.{decimals or '0'}")


def parse_unit_price(printed: str) -> Decimal | None:
    """Like an amount, but '0,981' is 0.981, because tills print three decimals here."""
    s = re.sub(r"€|EUR|\s", "", printed, flags=re.IGNORECASE)
    if re.fullmatch(r"\d+[.,]\d{3}", s):
        return Decimal(s.replace(",", "."))
    return parse_amount(s)


def parse_quantity(printed: str) -> tuple[Decimal | None, str | None]:
    """'0,482 kg' -> (0.482, 'kg'), '2 x' -> (2, None). The mark is always decimal."""
    m = re.fullmatch(r"(-?\d+(?:[.,]\d+)?)\s*([a-z]*)", printed.strip().lower())
    if not m:
        return None, None
    unit = m[2] if m[2] not in ("", "x") else None
    return Decimal(m[1].replace(",", ".")), unit


def parse_rate(printed: str) -> Decimal | None:
    """'21%' -> 21, '6,00 %' -> 6.00."""
    return parse_quantity(printed.replace("%", ""))[0]


def parse_date(printed: str) -> date | None:
    """Day, month, year, with an optional weekday before it and time after it."""
    s = printed.strip().lower().translate(str.maketrans("éèû", "eeu"))
    m = re.fullmatch(
        r"(?:[a-z]+[\s.,]+)?(\d{1,2})[\s./-]+(\d{1,2}|[a-z]+)[\s./-]+(\d{4}|\d{2})(?!\d).*", s
    )
    if not m:
        return None
    day, month, year = m.groups()
    if month.isdigit():
        month_number = int(month)
    else:
        month_number = next((n for name, n in MONTHS.items() if month.startswith(name)), 0)
    try:
        return date(int(year) + (2000 if len(year) == 2 else 0), month_number, int(day))
    except ValueError:
        return None


def parse_currency(printed: str) -> str | None:
    s = printed.strip().upper()
    if "€" in s:
        return "EUR"
    return s if re.fullmatch(r"[A-Z]{3}", s) else None


def _convert(field: Value, parse) -> None:
    if field.source == Source.USER:
        return
    field.value = field.flag = None
    if field.printed and field.printed.strip():
        field.value = parse(field.printed)
        if field.value is None:
            field.flag = "Could not be read"


def normalise(doc: Document) -> Document:
    """Return a copy with every printed value converted. Values the user typed are kept."""
    doc = doc.model_copy(deep=True)
    for field in (doc.seller, doc.document_number, doc.payment_reference):
        _convert(field, str.strip)
    _convert(doc.iban, lambda s: re.sub(r"\s", "", s).upper())
    _convert(doc.currency, parse_currency)
    for field in (doc.document_date, doc.due_date):
        _convert(field, parse_date)
    for field in (doc.subtotal, doc.total_vat, doc.total):
        _convert(field, parse_amount)
    for item in doc.line_items:
        _convert(item.description, str.strip)
        if item.quantity.source != Source.USER:
            if not re.search("[0-9a-z]", item.quantity.printed or "", re.IGNORECASE):
                item.quantity = Value()  # a dash means no quantity. OCR can also read a 1 as "一"
            item.unit = parse_quantity(item.quantity.printed or "")[1]
        _convert(item.quantity, lambda s: parse_quantity(s)[0])
        _convert(item.unit_price, parse_unit_price)
        _convert(item.line_total, parse_amount)
    for adjustment in doc.adjustments:
        _convert(adjustment.description, str.strip)
        _convert(adjustment.amount, parse_amount)
    # Some tills print a discount of 0, which changes nothing
    doc.adjustments = [a for a in doc.adjustments if a.amount.value != 0]
    for vat in doc.vat_lines:
        _convert(vat.rate, parse_rate)
        _convert(vat.taxable_amount, parse_amount)
        _convert(vat.vat_amount, parse_amount)
    if doc.subtotal.source != Source.USER and _includes_vat(doc):
        doc.subtotal = Value()
    return doc


def _includes_vat(doc: Document) -> bool:
    """The subtotal field is for an amount without VAT, which needs VAT on the receipt.

    A subtotal equal to the total still includes the VAT.
    """
    vat = [v.vat_amount.value for v in doc.vat_lines] + [doc.total_vat.value]
    if all(amount is None for amount in vat):
        return True
    return any(vat) and doc.subtotal.value == doc.total.value
