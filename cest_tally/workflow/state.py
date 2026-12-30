from typing import Any, TypedDict

from cest_tally.models.schema import Document


class State(TypedDict, total=False):
    source_path: str
    pages: list[Any]
    ocr_words: list[Any]
    raw_extraction: dict
    document: Document
    failed_checks: list[str]
    repair_attempts: int
    cost_first_extraction: float
    cost_total: float
