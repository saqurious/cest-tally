import io
import json
from pathlib import Path

import pytest
from openai import OpenAIError

from cest_tally.models.connector import Reply
from cest_tally.models.extraction import SINGLE_FIELDS
from cest_tally.models.schema import Document, Value
from cest_tally.reading.pdf import render_pages
from cest_tally.rules.normalise import normalise
from cest_tally.workflow.graph import build_graph
from evaluation.generate import build
from evaluation.scoring import score

SAMPLES = Path(__file__).parent.parent / "samples" / "synthetic"


class FakeModel:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def complete_json(self, system, user):
        self.prompts.append(user)
        if not self.replies:
            raise OpenAIError
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return Reply(reply)


def as_reply(doc: Document) -> str:
    """The reply of a model that makes no mistakes."""
    def line(item):
        return {"row": 1} | {k: v.printed for k, v in item if isinstance(v, Value)}

    return json.dumps({
        "document_type": "receipt",
        "language": doc.language,
        **{name: {"text": getattr(doc, name).printed, "row": 1} for name in SINGLE_FIELDS},
        "line_items": [line(i) for i in doc.line_items],
        "adjustments": [line(a) for a in doc.adjustments],
        "vat_lines": [line(v) for v in doc.vat_lines],
    })


def run(model, name="nl-01.pdf", file=None):
    file = file or (SAMPLES / name).read_bytes()
    return build_graph(model).invoke({"file": file, "file_name": name})


@pytest.mark.parametrize("language, number", [("nl", 3), ("fr", 6), ("en", 2)])
def test_correct_reply_scores_full_marks(language, number):
    expected, _ = build(language, number)
    result = run(FakeModel(as_reply(expected)), f"{language}-{number:02}.pdf")
    assert result["failed_checks"] == []
    outcomes = {s.outcome for s in score(normalise(expected), result["document"])}
    assert outcomes == {"correct"}


def test_photo_goes_through_ocr_to_the_model():
    expected, _ = build("fr", 9)
    page = render_pages((SAMPLES / "fr-09.pdf").read_bytes(), dpi=150)[0]
    photo = io.BytesIO()
    page.convert("RGB").save(photo, "JPEG")
    model = FakeModel(as_reply(expected))
    result = run(model, "photo.jpg", photo.getvalue())
    assert result["failed_checks"] == []
    assert "58,44" in model.prompts[0]


def test_model_gets_numbered_rows():
    expected, _ = build("nl", 1)
    model = FakeModel(as_reply(expected))
    run(model)
    assert model.prompts[0].startswith("1: Buurtmarkt Linde\n2: ")


def test_split_products_are_joined_and_repeated_ones_are_kept():
    reply = json.dumps({"document_type": "receipt", "line_items": [
        {"description": "SWEET POTATO"},
        {"description": "1Kg× 2.20", "quantity": "1Kg", "unit_price": "2.20", "line_total": "2.20"},
        {"description": "RED APPLE", "quantity": "3", "line_total": "1.50"},
        {"description": "Gingembre"},
        {"description": "Gingembre", "quantity": "0.08 Kg", "line_total": "0.55"},
        {"description": "TOMATES", "quantity": "1", "line_total": "2.00"},
        {"description": "TOMATES", "quantity": "1", "line_total": "2.00"},
    ]})
    items = run(FakeModel(reply))["document"].line_items
    assert [(i.description.printed, i.quantity.printed, i.line_total.printed) for i in items] == [
        ("SWEET POTATO", "1Kg", "2.20"), ("RED APPLE", "3", "1.50"),
        ("Gingembre", "0.08 Kg", "0.55"), ("TOMATES", "1", "2.00"), ("TOMATES", "1", "2.00"),
    ]


def test_bad_reply_is_asked_again_once():
    expected, _ = build("nl", 1)
    assert "document" in run(FakeModel("not json", as_reply(expected)))
    assert "could not be used" in run(FakeModel("not json", "{}"))["rejection"]


def test_no_result_when_the_model_fails_or_the_file_is_not_a_receipt():
    assert "model call failed" in run(FakeModel(OpenAIError()))["rejection"]
    assert "till receipt" in run(FakeModel('{"document_type": "other"}'))["rejection"]


@pytest.mark.parametrize("name, file, reason", [
    ("notes.txt", b"text", "Only PDF"),
    ("broken.pdf", b"%PDF-broken", "damaged"),
    ("large.pdf", b"0" * (10 * 1024 * 1024 + 1), "10 MB"),
    ("photo.jpg", b"image", "damaged"),
])
def test_files_that_cannot_be_read_never_reach_the_model(name, file, reason):
    assert reason in run(FakeModel(), name, file)["rejection"]


def test_result_is_kept_when_the_model_fails_during_repair(monkeypatch):
    monkeypatch.setenv("REPAIR_ENABLED", "true")
    result = run(FakeModel('{"document_type": "receipt"}'))
    assert result["failed_checks"] == ["V-9"]
    assert [a.outcome for a in result["attempts"]] == ["model call failed"]
    assert "rejection" not in result
