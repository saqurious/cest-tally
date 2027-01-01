"""Intake -> Read -> Protect -> Extract -> Normalise -> Validate -> (Repair -> Normalise)* -> Finalise.

A document that cannot be processed goes straight to Finalise with a rejection.
After a repair, only a version with fewer problems replaces the one before it.
"""
import io
from dataclasses import replace
from pathlib import Path

import pypdfium2
from langgraph.graph import END, StateGraph
from openai import OpenAIError
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

from cest_tally.models.connector import LLMClient
from cest_tally.models.extraction import extract_document
from cest_tally.models.settings import get_settings
from cest_tally.reading.ocr import read_image
from cest_tally.reading.pdf import read_text_layer, render_pages
from cest_tally.reading.rows import group_rows, join_row
from cest_tally.repair.agent import may_repair, repair, severity
from cest_tally.rules.normalise import normalise
from cest_tally.rules.privacy import hide_details, put_back
from cest_tally.rules.validation import run_checks
from cest_tally.workflow.state import State

FILE_TYPES = (".pdf", ".jpg", ".jpeg", ".png")
MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 5


def intake(state: State) -> dict:
    file_type = Path(state["file_name"]).suffix.lower()
    if file_type not in FILE_TYPES:
        return {"rejection": "Only PDF, JPG and PNG files can be read."}
    if len(state["file"]) > MAX_BYTES:
        return {"rejection": "The file is larger than 10 MB."}
    if file_type != ".pdf":
        return {}
    try:
        with pypdfium2.PdfDocument(state["file"]) as pdf:
            pages = len(pdf)
    except pypdfium2.PdfiumError:
        return {"rejection": "This PDF is damaged or locked, so it can't be opened."}
    return {"rejection": f"The file has more than {MAX_PAGES} pages."} if pages > MAX_PAGES else {}


def read(state: State) -> dict:
    settings = get_settings()
    if state["file_name"].lower().endswith(".pdf"):
        pages = read_text_layer(state["file"], settings.ocr_min_chars)
        if None in pages:
            images = render_pages(state["file"])
            pages = [read_image(images[i]) if words is None else words
                     for i, words in enumerate(pages)]
    else:
        try:
            pages = [read_image(Image.open(io.BytesIO(state["file"])))]
        except UnidentifiedImageError:
            return {"rejection": "This image is damaged, so it can't be opened."}
    rows = [group_rows(words, settings.row_group_factor) for words in pages]
    if not any(rows):
        return {"rejection": "No readable text was found. Try a clearer scan."}
    return {
        "pages": [[join_row(row) for row in page] for page in rows],
        "photo_rows": [page if page and page[0][0].photo else None for page in rows],
    }


def protect(state: State) -> dict:
    """From here on, only the text without personal details is used."""
    if not get_settings().hide_personal_details:
        return {}
    rows, hidden, needed = hide_details([row for page in state["pages"] for row in page])
    left = iter(rows)
    return {
        "pages": [[next(left) for _ in page] for page in state["pages"]],
        "hidden_details": hidden,
        "needed_values": needed,
    }


def extract(state: State, client: LLMClient) -> dict:
    try:
        document, replies = extract_document(state["pages"], client)
    except ValidationError:
        return {"rejection": "The model's answer could not be used. Please try again."}
    except OpenAIError as error:
        return {
            "rejection": f"The model call failed ({type(error).__name__}). "
                         "Check the connection and your usage limit.",
            "model_failed": True,
        }
    if document.document_type == "other":
        return {"rejection": "This doesn't look like a till receipt.", "replies": replies}
    for field in (document.iban, document.payment_reference, document.document_number):
        field.printed = put_back(field.printed, state.get("needed_values", {}))
    return {"document": document, "replies": replies}


def normalise_node(state: State) -> dict:
    return {"document": normalise(state["document"])}


def validate(state: State) -> dict:
    doc = state["document"]
    doc.checks = run_checks(doc)
    changes = {}
    best = state.get("best_document")
    if best is None:
        changes["first_document"] = doc
    elif severity(doc) < severity(best):
        attempts = state["attempts"]
        changes["attempts"] = [*attempts[:-1], replace(attempts[-1], outcome="better")]
    else:
        doc = best
    failed = [c.check_id for c in doc.checks if c.status == "failed"]
    return changes | {"document": doc, "best_document": doc, "failed_checks": failed}


def finalise(state: State) -> dict:
    return {}


def unless_rejected(next_step: str):
    return lambda state: "finalise" if state.get("rejection") else next_step


def route_after_validate(state: State) -> str:
    return "repair" if may_repair(state) else "finalise"


def build_graph(client: LLMClient | None = None):
    client = client or LLMClient()
    g = StateGraph(State)
    for name, fn in [
        ("intake", intake), ("read", read), ("protect", protect), ("extract", lambda state: extract(state, client)),
        ("normalise", normalise_node), ("validate", validate), ("repair", lambda state: repair(state, client)),
        ("finalise", finalise),
    ]:
        g.add_node(name, fn)
    g.set_entry_point("intake")
    for step, following in (("intake", "read"), ("read", "protect"), ("protect", "extract"),
                            ("extract", "normalise")):
        g.add_conditional_edges(step, unless_rejected(following), [following, "finalise"])
    g.add_edge("normalise", "validate")
    g.add_conditional_edges("validate", route_after_validate, ["repair", "finalise"])
    g.add_edge("repair", "normalise")
    g.add_edge("finalise", END)
    return g.compile()
