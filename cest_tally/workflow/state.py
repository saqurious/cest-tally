from typing import TypedDict

from cest_tally.models.connector import Reply
from cest_tally.models.schema import Document


class State(TypedDict, total=False):
    file: bytes
    file_name: str
    rejection: str  # why there is no result, in words for the user
    model_failed: bool  # the call itself failed, so the document says nothing about accuracy
    pages: list[list[str]]  # printed rows, by page
    document: Document
    replies: list[Reply]
    failed_checks: list[str]
    repair_attempts: int
