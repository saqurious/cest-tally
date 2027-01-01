"""The one result behind the page: opening documents, corrections, and exports."""
import csv
import io
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import streamlit as st

from cest_tally.models.connector import LLMClient
from cest_tally.models.schema import Adjustment, Document, LineItem, Source, Value, VatLine
from cest_tally.models.settings import Settings, get_settings
from cest_tally.rules.normalise import (
    normalise,
    parse_amount,
    parse_date,
    parse_quantity,
    parse_rate,
    parse_unit_price,
)
from cest_tally.rules.validation import run_checks
from cest_tally.workflow.graph import build_graph

NEXT_STEP = {"intake": "Reading the text…", "read": "Hiding personal details…",
             "protect": "Filling in the fields…",
             "validate": "Looking again at doubtful values…"}
SAMPLES_DIR = Path(__file__).parent.parent / "samples"
SAMPLES = sorted(p.stem for p in SAMPLES_DIR.glob("*.json"))

# Label, field and parser for each editable value
FIELDS = [
    ("Merchant", "seller", str.strip),
    ("Receipt number", "document_number", str.strip),
    ("Date", "document_date", parse_date),
    ("Subtotal, excluding VAT", "subtotal", parse_amount),
    ("Total VAT", "total_vat", parse_amount),
    ("Total to pay", "total", parse_amount),
    ("IBAN", "iban", lambda s: s.replace(" ", "").upper()),
    ("Payment reference", "payment_reference", str.strip),
]
TABLES = {
    "line_items": ("Line items", LineItem, [
        ("Description", "description", str.strip),
        ("Quantity", "quantity", lambda s: parse_quantity(s)[0]),
        ("Unit price", "unit_price", parse_unit_price),
        ("Line total", "line_total", parse_amount),
    ]),
    "adjustments": ("Discounts, deposits and rounding", Adjustment, [
        ("Description", "description", str.strip),
        ("Amount", "amount", parse_amount),
    ]),
    "vat_lines": ("VAT", VatLine, [
        ("Rate %", "rate", parse_rate),
        ("Taxable amount", "taxable_amount", parse_amount),
        ("VAT amount", "vat_amount", parse_amount),
    ]),
}


def connection() -> Settings:
    """What the user entered on the Connection page, or else the settings in .env."""
    return st.session_state.get("connection") or get_settings()


def _open(doc: Document | None, file_name: str, file: bytes) -> None:
    st.session_state.update(file_name=file_name, file=file, rejection=None, hidden=0)
    _set_result(doc)


def _set_result(doc: Document | None) -> None:
    if doc:
        doc = normalise(doc)
        doc.checks = run_checks(doc)
    # A new version number makes the edit boxes reload from the new result
    version = st.session_state.get("version", 0) + 1
    st.session_state.update(doc=doc, confirmed=False, version=version)


def open_sample() -> None:
    path = SAMPLES_DIR / f"{st.session_state.sample}.json"
    pdf = path.with_suffix(".pdf")
    _open(Document.model_validate_json(path.read_text("utf-8")), pdf.name, pdf.read_bytes())


def open_upload() -> None:
    upload = st.session_state.upload
    if upload is None:
        open_sample()
    else:
        _open(None, upload.name, upload.getvalue())


def read_upload() -> None:
    """Run the workflow on the uploaded file, showing the current step."""
    settings = connection()
    if not (settings.llm_api_key.get_secret_value() and settings.llm_base_url and settings.llm_model):
        st.session_state.rejection = (
            "No model is connected. Set it up on the Connection page, or open a sample.")
        return
    with st.status("Checking the file…") as status:
        result = {}
        steps = build_graph(LLMClient(settings)).stream(
            {"file": st.session_state.file, "file_name": st.session_state.file_name},
            stream_mode="updates",
        )
        for update in steps:
            step, changes = next(iter(update.items()))
            result.update(changes or {})
            status.update(label=NEXT_STEP.get(step, "Checking the amounts…"))
    st.session_state.rejection = result.get("rejection")
    st.session_state.hidden = result.get("hidden_details", 0)
    _set_result(result.get("document"))


def display(field: Value, unit: str | None = None) -> str:
    value = field.value
    if value is None:
        return field.printed or ""
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, Decimal) and unit is None:
        return f"{value:.2f}" if value == round(value, 2) else str(value)
    return f"{value} {unit}" if unit else str(value)


def table_rows(doc: Document, name: str) -> list[dict[str, str]]:
    columns = TABLES[name][2]
    return [
        {
            label: display(getattr(row, field), row.unit or "" if field == "quantity" else None)
            for label, field, _ in columns
        }
        for row in getattr(doc, name)
    ]


def _correct(field: Value, text: str, shown: str, parse) -> None:
    text = text.strip()
    if text == shown:
        return
    field.value = parse(text) if text else None
    field.flag = "Could not be read" if text and field.value is None else None
    field.source = Source.USER


def recheck(texts: dict[str, str], tables: dict) -> None:
    """Apply the user's corrections, then convert and check again."""
    doc = st.session_state.doc.model_copy(deep=True)
    for _, name, parse in FIELDS:
        field = getattr(doc, name)
        _correct(field, texts[name], display(field), parse)
    for name, edited in tables.items():
        _, row_type, columns = TABLES[name]
        old_rows, shown_rows = getattr(doc, name), table_rows(doc, name)
        rows = []
        for index, cells in edited.fillna("").iterrows():
            known = index < len(old_rows)
            row = old_rows[index] if known else row_type()
            for label, field, parse in columns:
                shown = shown_rows[index][label] if known else ""
                _correct(getattr(row, field), cells[label], shown, parse)
                if field == "quantity" and cells[label].strip() != shown:
                    row.unit = parse_quantity(cells[label])[1]
            rows.append(row)
        setattr(doc, name, rows)
    _set_result(doc)


def to_json(doc: Document, status: str) -> str:
    return json.dumps({"status": status, **doc.model_dump(mode="json")}, indent=2, ensure_ascii=False)


def to_csv(doc: Document) -> bytes:
    """Line items with semicolons and decimal commas, as Belgian Excel expects."""
    def number(field: Value) -> str:
        return "" if field.value is None else str(field.value).replace(".", ",")

    out = io.StringIO()
    writer = csv.writer(out, delimiter=";")
    writer.writerow(["Description", "Quantity", "Unit", "Unit price", "Line total"])
    for item in doc.line_items:
        writer.writerow([
            item.description.value or "", number(item.quantity), item.unit or "",
            number(item.unit_price), number(item.line_total),
        ])
    return out.getvalue().encode("utf-8-sig")
