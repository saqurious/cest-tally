"""Accuracy scoring. Errors are counted as wrong, missed or invented."""
from decimal import Decimal

from rapidfuzz import fuzz

SELLER_MIN_SIMILARITY = 90   # percent
ITEM_MIN_SIMILARITY = 80     # percent


def exact(expected, actual) -> bool:
    """Dates, amounts, VAT and currency must match exactly."""
    if isinstance(expected, Decimal) or isinstance(actual, Decimal):
        return expected == actual
    return expected == actual


def seller_ok(expected: str, actual: str) -> bool:
    return fuzz.ratio(expected.casefold(), actual.casefold()) >= SELLER_MIN_SIMILARITY


def item_ok(expected: str, actual: str) -> bool:
    return fuzz.ratio(expected.casefold(), actual.casefold()) >= ITEM_MIN_SIMILARITY
