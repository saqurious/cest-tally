"""Result data model. Each value keeps its printed text beside the converted value."""
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class Source(str, Enum):
    MODEL = "model"
    REPAIR = "repair"
    USER = "user"


class Location(BaseModel):
    page: int
    row: int


class Value(BaseModel, Generic[T]):
    printed: str | None = None
    value: T | None = None  # converted by code, not by the model
    location: Location | None = None
    source: Source = Source.MODEL
    flag: str | None = None
    before: str | None = None  # what was here before the repair agent changed it


Text = Value[str]
Amount = Value[Decimal]
Date = Value[date]


class LineItem(BaseModel):
    description: Text = Field(default_factory=Text)
    quantity: Amount = Field(default_factory=Amount)
    unit: str | None = None  # such as "kg", filled from the printed quantity
    unit_price: Amount = Field(default_factory=Amount)
    line_total: Amount = Field(default_factory=Amount)


class Adjustment(BaseModel):
    """Discount (negative), deposit or cash rounding."""
    description: Text = Field(default_factory=Text)
    amount: Amount = Field(default_factory=Amount)


class VatLine(BaseModel):
    rate: Amount = Field(default_factory=Amount)  # percent
    taxable_amount: Amount = Field(default_factory=Amount)
    vat_amount: Amount = Field(default_factory=Amount)


class CheckResult(BaseModel):
    check_id: str
    status: Literal["passed", "failed", "skipped"]
    fields: list[str] = Field(default_factory=list)  # such as "line_items[0].line_total"
    reason: str = ""


class Document(BaseModel):
    document_type: Literal["receipt", "other"] | None = None
    language: Literal["nl", "fr", "en"] | None = None
    seller: Text = Field(default_factory=Text)
    document_date: Date = Field(default_factory=Date)
    due_date: Date = Field(default_factory=Date)
    currency: Text = Field(default_factory=Text)
    document_number: Text = Field(default_factory=Text)
    line_items: list[LineItem] = Field(default_factory=list)
    adjustments: list[Adjustment] = Field(default_factory=list)
    vat_lines: list[VatLine] = Field(default_factory=list)
    subtotal: Amount = Field(default_factory=Amount)  # excluding VAT
    total_vat: Amount = Field(default_factory=Amount)
    total: Amount = Field(default_factory=Amount)
    iban: Text = Field(default_factory=Text)
    payment_reference: Text = Field(default_factory=Text)
    checks: list[CheckResult] = Field(default_factory=list)
