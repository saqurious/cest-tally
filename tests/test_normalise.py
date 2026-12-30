from datetime import date
from decimal import Decimal

from cest_tally.rules.normalise import parse_amount, parse_date


def test_amounts():
    assert parse_amount("1.234,56") == Decimal("1234.56")
    assert parse_amount("0,482") == Decimal("0.482")
    assert parse_amount("12.50") == Decimal("12.50")
    assert parse_amount("â‚¬ 7,99") == Decimal("7.99")
    assert parse_amount("abc") is None


def test_dates_are_day_month_year():
    assert parse_date("03/04/2026") == date(2026, 4, 3)
    assert parse_date("28.12.26") == date(2026, 12, 28)
    assert parse_date("28/28/2026") is None
