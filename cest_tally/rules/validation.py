"""The seven receipt checks. Fixed code decides pass or fail, never the model.

V-3 and V-7 apply only to invoices, which are not in the pilot.
"""
from datetime import date
from decimal import Decimal

from cest_tally.models.schema import CheckResult, Document

TOLERANCE = Decimal("0.05")


def _differs(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) > TOLERANCE


def _result(check_id: str, ran: bool, fields: list[str], reasons: list[str]) -> CheckResult:
    if not ran:
        return CheckResult(check_id=check_id, status="skipped")
    if not reasons:
        return CheckResult(check_id=check_id, status="passed")
    return CheckResult(
        check_id=check_id, status="failed", fields=fields, reason="; ".join(reasons)
    )


def check_line_totals(doc: Document) -> CheckResult:
    ran, fields, reasons = False, [], []
    for i, item in enumerate(doc.line_items):
        quantity, price, total = item.quantity.value, item.unit_price.value, item.line_total.value
        # Only weighed products have a quantity with decimals, unless the amounts prove it right
        is_odd = quantity is not None and item.unit is None and quantity % 1 != 0
        if None in (quantity, price, total):
            if is_odd:
                ran = True
                fields.append(f"line_items[{i}].quantity")
                reasons.append(f"Line {i + 1}: a quantity of {quantity} is unlikely")
            continue
        ran = True
        if _differs(quantity * price, total):
            fields += [f"line_items[{i}].{f}" for f in ("quantity", "unit_price", "line_total")]
            reasons.append(f"Line {i + 1}: {quantity} × {price} is not {total}")
    return _result("V-1", ran, fields, reasons)


def calculated_total(doc: Document) -> Decimal | None:
    """Lines plus adjustments, or None when an amount is missing."""
    amounts = [item.line_total.value for item in doc.line_items]
    amounts += [a.amount.value for a in doc.adjustments]
    return None if not doc.line_items or None in amounts else sum(amounts)


def check_total(doc: Document) -> CheckResult:
    calculated, total = calculated_total(doc), doc.total.value
    if None in (calculated, total):
        return _result("V-2", False, [], [])
    fields = [f"line_items[{i}].line_total" for i in range(len(doc.line_items))]
    fields += [f"adjustments[{i}].amount" for i in range(len(doc.adjustments))] + ["total"]
    reasons = []
    if _differs(calculated, total):
        reasons.append(f"Lines and adjustments add up to {calculated}, not {total}")
    return _result("V-2", True, fields, reasons)


def check_vat_lines(doc: Document) -> CheckResult:
    ran, fields, reasons = False, [], []
    for i, vat in enumerate(doc.vat_lines):
        rate, taxable, amount = vat.rate.value, vat.taxable_amount.value, vat.vat_amount.value
        if None in (rate, taxable, amount):
            continue
        ran = True
        if _differs(taxable * rate / 100, amount):
            fields += [f"vat_lines[{i}].{f}" for f in ("rate", "taxable_amount", "vat_amount")]
            reasons.append(f"{rate}% of {taxable} is not {amount}")
    return _result("V-4", ran, fields, reasons)


def check_subtotal(doc: Document) -> CheckResult:
    subtotal, vat, total = doc.subtotal.value, doc.total_vat.value, doc.total.value
    taxable = [v.taxable_amount.value for v in doc.vat_lines]
    if vat is None and subtotal is not None and taxable and None not in taxable:
        added = sum(taxable)
        reasons = [f"The VAT lines add up to {added}, not {subtotal}"]
        return _result("V-5", True, ["subtotal"], reasons if _differs(added, subtotal) else [])
    if None in (subtotal, vat, total):
        return _result("V-5", False, [], [])
    reasons = []
    if _differs(subtotal + vat, total):
        reasons.append(f"{subtotal} plus VAT of {vat} is not {total}")
    return _result("V-5", True, ["subtotal", "total_vat", "total"], reasons)


def check_date(doc: Document) -> CheckResult:
    field, reasons = doc.document_date, []
    if field.value is None and field.printed:
        reasons.append(f"{field.printed} is not a valid date")
    elif field.value and field.value > date.today():
        reasons.append(f"{field.value} is in the future")
    return _result("V-6", bool(field.value or field.printed), ["document_date"], reasons)


def check_iban(doc: Document) -> CheckResult:
    iban = doc.iban.value
    if not iban:
        return _result("V-8", False, [], [])
    valid = iban.isascii() and iban.isalnum() and 15 <= len(iban) <= 34
    # Standard test: move four characters to the end, letters become 10-35, remainder is 1
    if valid:
        valid = int("".join(str(int(c, 36)) for c in iban[4:] + iban[:4])) % 97 == 1
    return _result("V-8", True, ["iban"], [] if valid else ["The IBAN check digits are wrong"])


def check_required(doc: Document) -> CheckResult:
    names = {"seller": "seller", "document_date": "date", "total": "total to pay"}
    missing = {field: name for field, name in names.items() if getattr(doc, field).value is None}
    for i, item in enumerate(doc.line_items):
        if item.line_total.value is None:
            missing[f"line_items[{i}].line_total"] = f"line total in row {i + 1}"
    reasons = [f"Missing: {', '.join(missing.values())}"] if missing else []
    return _result("V-9", True, list(missing), reasons)


def run_checks(doc: Document) -> list[CheckResult]:
    return [
        check(doc)
        for check in (
            check_line_totals, check_total, check_vat_lines, check_subtotal,
            check_date, check_iban, check_required,
        )
    ]
