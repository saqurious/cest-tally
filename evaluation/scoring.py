"""Accuracy scoring. Each value is correct, wrong, missed or invented."""
import re
from dataclasses import dataclass

from pydantic import BaseModel
from rapidfuzz import fuzz

from cest_tally.models.schema import Document, Value

SELLER_MIN_SIMILARITY = 90  # percent
ITEM_MIN_SIMILARITY = 80  # percent

GROUPS = {
    "Header": ("seller", "document_date", "currency", "document_number"),
    "Totals and VAT": ("subtotal", "total_vat", "total"),
    "Payment details": ("iban", "payment_reference"),
}


@dataclass
class Score:
    group: str
    field: str
    outcome: str
    expected: str | None = None
    actual: str | None = None


def _similar(a: str, b: str, minimum: int) -> bool:
    return fuzz.ratio(a.casefold(), b.casefold()) >= minimum


def _contains(a: str, b: str) -> bool:
    """'Colruyt' and 'Colruyt Food Retail S.A.' are the same seller."""
    shorter, longer = sorted((a.casefold().split(), b.casefold().split()), key=len)
    return any(longer[i:i + len(shorter)] == shorter for i in range(len(longer)))


def _same(name: str, expected, actual) -> bool:
    if name == "seller":
        return _similar(expected, actual, SELLER_MIN_SIMILARITY) or _contains(expected, actual)
    if isinstance(expected, str):
        return re.sub(r"\s", "", expected) == re.sub(r"\s", "", actual)
    return expected == actual


def _compare(name: str, expected: Value, actual: Value) -> str:
    if expected.value is None:
        return "correct" if not actual.printed else "invented"
    if actual.value is None:
        return "wrong" if actual.printed else "missed"
    return "correct" if _same(name, expected.value, actual.value) else "wrong"


def _show(line: BaseModel) -> str:
    return " | ".join(v.printed or "-" for _, v in line if isinstance(v, Value))


def _compare_lines(group: str, field: str, expected: list, actual: list, label: str, exact: tuple) -> list[Score]:
    """Match each expected line to a line with the same label, then compare its other values."""
    def same_label(a, b) -> bool:
        a, b = getattr(a, label).value, getattr(b, label).value
        if isinstance(a, str) and isinstance(b, str):
            return _similar(a, b, ITEM_MIN_SIMILARITY)
        return a == b

    def all_same(a, b) -> bool:
        return all(getattr(a, n).value == getattr(b, n).value for n in exact)

    scores, left = [], list(actual)
    for line in expected:
        candidates = [other for other in left if same_label(line, other)]
        if not candidates:
            scores.append(Score(group, field, "missed", _show(line)))
            continue
        best = next((other for other in candidates if all_same(line, other)), candidates[0])
        left = [other for other in left if other is not best]
        outcome = "correct" if all_same(line, best) else "wrong"
        scores.append(Score(group, field, outcome, _show(line), _show(best)))
    return scores + [Score(group, field, "invented", None, _show(line)) for line in left]


def score(expected: Document, actual: Document) -> list[Score]:
    """Both documents must be normalised first."""
    scores = [
        Score(group, name, _compare(name, getattr(expected, name), getattr(actual, name)),
              getattr(expected, name).printed, getattr(actual, name).printed)
        for group, names in GROUPS.items() for name in names
    ]
    scores += _compare_lines("Totals and VAT", "vat_lines", expected.vat_lines, actual.vat_lines,
                             "rate", ("taxable_amount", "vat_amount"))
    scores += _compare_lines("Line items", "line_items", expected.line_items, actual.line_items,
                             "description", ("quantity", "unit_price", "line_total"))
    scores += _compare_lines("Line items", "adjustments", expected.adjustments, actual.adjustments,
                             "description", ("amount",))
    return scores
