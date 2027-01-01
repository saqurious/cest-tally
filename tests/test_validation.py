from datetime import date, timedelta

import pytest

from cest_tally.models.schema import Adjustment, Amount, Date, Document, LineItem, Text, VatLine
from cest_tally.rules.normalise import normalise
from cest_tally.rules.validation import run_checks


def receipt() -> Document:
    return Document(
        seller=Text(printed="Buurtwinkel"),
        document_date=Date(printed="28/12/2025"),
        line_items=[
            LineItem(quantity=Amount(printed="2 x"), unit_price=Amount(printed="1,29"),
                     line_total=Amount(printed="2,58")),
            LineItem(quantity=Amount(printed="0,482 kg"), unit_price=Amount(printed="2,49"),
                     line_total=Amount(printed="1,20")),
        ],
        adjustments=[Adjustment(amount=Amount(printed="-0,50"))],
        vat_lines=[VatLine(rate=Amount(printed="6%"), taxable_amount=Amount(printed="3,09"),
                           vat_amount=Amount(printed="0,19"))],
        subtotal=Amount(printed="3,09"),
        total_vat=Amount(printed="0,19"),
        total=Amount(printed="3,28"),
        iban=Text(printed="BE68 5390 0754 7034"),
    )


def status(doc: Document) -> dict[str, str]:
    return {c.check_id: c.status for c in run_checks(normalise(doc))}


def test_correct_receipt_passes_all_seven():
    assert status(receipt()) == dict.fromkeys(
        ["V-1", "V-2", "V-4", "V-5", "V-6", "V-8", "V-9"], "passed"
    )


def test_empty_document_skips_everything_except_required_fields():
    result = status(Document())
    assert result.pop("V-9") == "failed"
    assert set(result.values()) == {"skipped"}


@pytest.mark.parametrize("check_id, change", [
    ("V-1", lambda d: setattr(d.line_items[0].unit_price, "printed", "1,92")),
    ("V-2", lambda d: setattr(d.line_items[0].line_total, "printed", "2,85")),
    ("V-4", lambda d: setattr(d.vat_lines[0].rate, "printed", "21%")),
    ("V-5", lambda d: setattr(d.subtotal, "printed", "3,90")),
    ("V-6", lambda d: setattr(d.document_date, "printed", "28/28/2025")),
    ("V-8", lambda d: setattr(d.iban, "printed", "BE68 5390 0754 7035")),
    ("V-9", lambda d: setattr(d.seller, "printed", None)),
])
def test_each_check_fails(check_id, change):
    doc = receipt()
    change(doc)
    assert status(doc)[check_id] == "failed"


def test_odd_quantity_fails_when_nothing_proves_it():
    doc = receipt()
    doc.line_items[0].quantity.printed = "1,09"
    doc.line_items[0].unit_price.printed = None
    assert status(doc)["V-1"] == "failed"
    doc.line_items[0].quantity.printed = "2"
    assert status(doc)["V-1"] == "passed"


def test_missing_line_total_fails():
    doc = receipt()
    doc.line_items[1].line_total.printed = None
    assert status(doc)["V-9"] == "failed"


def test_subtotal_is_compared_with_the_vat_lines_when_no_total_vat_is_printed():
    doc = receipt()
    doc.total_vat.printed = None
    assert status(doc)["V-5"] == "passed"
    doc.subtotal.printed = "3,01"
    assert status(doc)["V-5"] == "failed"


def test_future_date_fails():
    doc = receipt()
    doc.document_date.printed = (date.today() + timedelta(days=1)).strftime("%d/%m/%Y")
    assert status(doc)["V-6"] == "failed"


@pytest.mark.parametrize("total, expected", [("3,33", "passed"), ("3,34", "failed")])
def test_five_cent_tolerance(total, expected):
    doc = receipt()
    doc.total.printed = total
    assert status(doc)["V-2"] == expected


def test_failed_check_names_the_fields():
    doc = receipt()
    doc.line_items[1].line_total.printed = "2,10"
    check = run_checks(normalise(doc))[0]
    assert check.fields == [
        "line_items[1].quantity", "line_items[1].unit_price", "line_items[1].line_total"
    ]
