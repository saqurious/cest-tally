from decimal import Decimal

from cest_tally.rules.validation import within_tolerance


def test_tolerance():
    assert within_tolerance(Decimal("10.00"), Decimal("10.05"))
    assert not within_tolerance(Decimal("10.00"), Decimal("10.06"))
