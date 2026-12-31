from collections import Counter

from cest_tally.rules.normalise import normalise
from evaluation.generate import build
from evaluation.scoring import score


def outcomes(change) -> Counter:
    expected, _ = build("nl", 3)
    actual = expected.model_copy(deep=True)
    change(actual)
    return Counter((s.field, s.outcome) for s in score(normalise(expected), normalise(actual))
                   if s.outcome != "correct")


def test_wrong_missed_and_invented_values():
    assert outcomes(lambda d: setattr(d.total, "printed", "1,00")) == {("total", "wrong"): 1}
    assert outcomes(lambda d: setattr(d.iban, "printed", None)) == {("iban", "missed"): 1}
    assert outcomes(lambda d: setattr(d.payment_reference, "printed", "123")) == {
        ("payment_reference", "invented"): 1
    }


def test_wrong_unit_price_counts():
    assert outcomes(lambda d: setattr(d.line_items[0].unit_price, "printed", "9,99")) == {
        ("line_items", "wrong"): 1
    }


def test_missing_and_extra_lines_count():
    assert outcomes(lambda d: d.line_items.pop()) == {("line_items", "missed"): 1}
    assert outcomes(lambda d: d.adjustments.append(d.adjustments[0].model_copy(deep=True))) == {
        ("adjustments", "invented"): 1
    }


def test_shorter_shop_name_is_accepted():
    assert not outcomes(lambda d: setattr(d.seller, "printed", "BUURTMARKT"))
    assert outcomes(lambda d: setattr(d.seller, "printed", "Markt")) == {("seller", "wrong"): 1}


def test_small_description_differences_are_accepted():
    assert not outcomes(lambda d: setattr(d.line_items[0].description, "printed", "Spagheti 500g"))
