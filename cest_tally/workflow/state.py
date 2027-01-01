from typing import TypedDict

from cest_tally.models.connector import Reply
from cest_tally.models.schema import Document
from cest_tally.reading.rows import Word
from cest_tally.repair.agent import Attempt


class State(TypedDict, total=False):
    file: bytes
    file_name: str
    rejection: str  # why there is no result, in words for the user
    model_failed: bool  # the call itself failed, so the document says nothing about accuracy
    pages: list[list[str]]  # printed rows, by page. After Protect, without personal details
    hidden_details: int  # how many were hidden
    needed_values: dict[str, str]  # what stands behind marks such as [IBAN1]
    photo_rows: list[list[list[Word]] | None]  # the same rows with positions, for photos only
    document: Document
    first_document: Document  # before any repair
    best_document: Document  # the version with the fewest problems so far
    replies: list[Reply]
    failed_checks: list[str]
    attempts: list[Attempt]
    repair_replies: list[Reply]
    repair_stopped: bool
