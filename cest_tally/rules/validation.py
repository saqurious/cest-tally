"""Validation checks V-1 to V-9. Fixed code decides pass/fail, never the model."""
from decimal import Decimal

from cest_tally.models.schema import CheckResult, Document

TOLERANCE = Decimal("0.05")


def within_tolerance(a: Decimal, b: Decimal, tol: Decimal = TOLERANCE) -> bool:
    return abs(a - b) <= tol


def run_checks(doc: Document) -> list[CheckResult]:
    """Run V-1 ... V-9.

    Receipts: lines + adjustments == total (VAT included).
    Invoices: lines + adjustments == subtotal.
    """
    # TODO: implement the nine checks from 02-cest-tally-functional-requirements.
    return []
