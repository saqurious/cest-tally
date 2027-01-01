from datetime import date
from decimal import Decimal

import pytest

from cest_tally.models.schema import Adjustment, Amount, Document, LineItem, Source
from cest_tally.rules.normalise import (
    normalise,
    parse_amount,
    parse_date,
    parse_quantity,
    parse_rate,
    parse_unit_price,
)


@pytest.mark.parametrize("printed, expected", [
    ("1.234,56", "1234.56"),
    ("1,234.56", "1234.56"),
    ("1.234", "1234"),
    ("1.234.567", "1234567"),
    ("12.50", "12.50"),
    ("€ 7,99", "7.99"),
    ("7,99 EUR", "7.99"),
    ("-0,50", "-0.50"),
    ("1,50-", "-1.50"),
])
def test_amounts(printed, expected):
    assert parse_amount(printed) == Decimal(expected)


@pytest.mark.parametrize("printed", ["abc", "1,Z9", "", "1,23,45"])
def test_unreadable_amounts(printed):
    assert parse_amount(printed) is None


def test_unit_prices_may_have_three_decimals():
    assert parse_unit_price("0,981") == Decimal("0.981")
    assert parse_unit_price("€ 1.899") == Decimal("1.899")
    assert parse_unit_price("12,50") == Decimal("12.50")


def test_quantities_and_rates():
    assert parse_quantity("0,482 kg") == (Decimal("0.482"), "kg")
    assert parse_quantity("2 x") == (Decimal(2), None)
    assert parse_quantity("veel") == (None, None)
    assert parse_rate("21%") == 21
    assert parse_rate("6,00 %") == 6


@pytest.mark.parametrize("printed, expected", [
    ("03/04/2026", date(2026, 4, 3)),
    ("28.12.26", date(2026, 12, 28)),
    ("28-12-2026 14:32", date(2026, 12, 28)),
    ("Samedi 14/11/2026 10:30", date(2026, 11, 14)),
    ("5 mrt 2026", date(2026, 3, 5)),
    ("1 août 2026", date(2026, 8, 1)),
    ("14 juillet 2026", date(2026, 7, 14)),
    ("9 June 2026", date(2026, 6, 9)),
    ("15/10/2025 - 10:30", date(2025, 10, 15)),
    ("28/28/2026", None),
    ("28/12/202", None),
    ("gisteren", None),
])
def test_dates(printed, expected):
    assert parse_date(printed) == expected


def test_discount_of_zero_is_dropped():
    doc = Document(adjustments=[
        Adjustment(amount=Amount(printed="€ 0")), Adjustment(amount=Amount(printed="-0,50")),
    ])
    assert [a.amount.printed for a in normalise(doc).adjustments] == ["-0,50"]


@pytest.mark.parametrize("subtotal, vat, expected", [
    ("28,85", None, None),
    ("33,12", "1,80", None),
    ("31,32", "1,80", "31,32"),
])
def test_subtotal_that_includes_vat_is_dropped(subtotal, vat, expected):
    doc = Document(
        subtotal=Amount(printed=subtotal), total_vat=Amount(printed=vat), total=Amount(printed="33,12")
    )
    assert normalise(doc).subtotal.printed == expected


def test_normalise_flags_unreadable_and_keeps_user_values():
    doc = Document(
        total=Amount(printed="1,Z9"),
        subtotal=Amount(printed="1,Z9", value=Decimal("1.29"), source=Source.USER),
        line_items=[LineItem(quantity=Amount(printed="0,482 kg"))],
    )
    result = normalise(doc)
    assert result.total.value is None
    assert result.total.printed == "1,Z9"
    assert result.total.flag
    assert result.subtotal.value == Decimal("1.29")
    assert result.line_items[0].unit == "kg"


@pytest.mark.parametrize("printed, flag", [("--", None), ("—", None), ("一", None), ("l", "Could not be read")])
def test_dash_as_quantity_means_no_quantity(printed, flag):
    doc = normalise(Document(line_items=[LineItem(quantity=Amount(printed=printed))]))
    assert doc.line_items[0].quantity.value is None
    assert doc.line_items[0].quantity.flag == flag
