"""Result data model. Money is Decimal. Each value keeps printed text and converted value."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class Source(str, Enum):
    PDF_TEXT = "pdf_text"
    OCR = "ocr"
    MODEL = "model"
    REPAIR = "repair"
    USER = "user"


class Location(BaseModel):
    page: int
    bbox: tuple[float, float, float, float] | None = None  # x0, y0, x1, y1


class Value(BaseModel):
    """One extracted value."""
    printed: str | None = None          # exactly as printed on the document
    value: Decimal | date | str | None = None  # converted by code, not by the model
    location: Location | None = None
    source: Source = Source.MODEL
    flag: str | None = None             # e.g. "failed V-3"


class LineItem(BaseModel):
    description: Value = Field(default_factory=Value)
    quantity: Value = Field(default_factory=Value)
    unit_price: Value = Field(default_factory=Value)
    amount: Value = Field(default_factory=Value)
    vat_rate: Value = Field(default_factory=Value)


class CheckResult(BaseModel):
    check_id: str          # "V-1" ... "V-9"
    passed: bool
    detail: str = ""


class Document(BaseModel):
    kind: str = "unknown"  # "receipt" | "invoice"
    language: str | None = None
    seller: Value = Field(default_factory=Value)
    document_date: Value = Field(default_factory=Value)
    currency: Value = Field(default_factory=Value)
    total_printed: Value = Field(default_factory=Value)
    total_calculated: Value = Field(default_factory=Value)
    vat_total: Value = Field(default_factory=Value)
    line_items: list[LineItem] = Field(default_factory=list)
    checks: list[CheckResult] = Field(default_factory=list)
    verified: bool = False  # only after all checks pass AND the user confirms
