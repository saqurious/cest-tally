import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from cest_tally.models.schema import Source
from evaluation.run_eval import SETS


@pytest.fixture
def app():
    return AppTest.from_file(str(Path(__file__).parent.parent / "app" / "main.py"), default_timeout=30)


def button(app, label):
    return next(b for b in app.button if b.label == label)


def text_input(app, label):
    return next(t for t in app.text_input if t.label == label)


def page_text(app):
    return " ".join(m.value for m in app.markdown)


def test_correct_receipt_can_be_confirmed(app):
    app.run()
    app.selectbox(key="sample").set_value("buurtwinkel").run()
    assert "Ready to confirm" in page_text(app)
    button(app, "Confirm").click().run()
    assert "Verified" in page_text(app)
    assert not app.exception


def test_wrong_receipt_cannot_be_confirmed(app):
    app.run()
    app.selectbox(key="sample").set_value("cafe_le_parisien").run()
    assert "Needs review" in page_text(app)
    assert button(app, "Confirm").disabled
    assert {"Printed total", "Calculated total"} <= {m.label for m in app.metric}
    assert not app.exception


def test_correction_reruns_the_checks_and_removes_verified(app):
    app.run()
    app.selectbox(key="sample").set_value("buurtwinkel").run()
    button(app, "Confirm").click().run()
    text_input(app, "Total to pay").set_value("9,99")
    button(app, "Recheck").click().run()
    assert "Needs review" in page_text(app)
    text_input(app, "Total to pay").set_value("6,03")
    button(app, "Recheck").click().run()
    assert "Ready to confirm" in page_text(app)


def saved_document(name, correct, before, **values):
    def scores(number):
        return [{"group": "Header", "field": "seller", "expected": "A", "actual": "A" if i < number else "B",
                 "outcome": "correct" if i < number else "wrong"} for i in range(4)]

    return {
        "name": name, "language": "nl", "quality": "pdf", "rejection": None, "seconds": 10,
        "input_tokens": 1000, "output_tokens": 500, "failed_checks": [], "scores": scores(correct),
        "before_repair": {"failed_checks": ["V-2"], "scores": scores(before)},
        "attempts": [{"seconds": 4}], "repair_input_tokens": 1000, "repair_output_tokens": 0,
    } | values


@pytest.fixture
def open_accuracy(app, tmp_path, monkeypatch):
    for name in SETS:
        monkeypatch.setitem(SETS, name, (tmp_path, tmp_path / name))

    def open_page(*reports):
        folder = tmp_path / "synthetic"
        folder.mkdir()
        for hour, (model, documents) in enumerate(reports, 10):
            (folder / f"synthetic-{model}-prompt6-2027-01-01-{hour}00.json").write_text(json.dumps({
                "date": f"2027-01-01T{hour}:00", "model": model, "prompt_version": "6",
                "repair_version": "1", "receipts": 2, "documents": documents,
            }), "utf-8")
        app.run()
        app.switch_page("accuracy.py").run()
        assert not app.exception
        return app

    return open_page


def test_accuracy_page_without_reports(open_accuracy):
    assert "No test report yet" in open_accuracy().info[0].value


def test_accuracy_page_shows_the_effect_of_the_agent(open_accuracy):
    page = open_accuracy(("gpt-4.1-mini", [saved_document("nl-01", 4, 2), saved_document("nl-02", 3, 3)]))
    metrics = {m.label: m.value for m in page.metric}
    assert metrics["Values correct"] == "87.5%"
    assert metrics["Mistakes not flagged"] == "1 receipts"
    assert metrics["Cost per 1,000 receipts"] == "$1.60"
    off, on = page.dataframe[1].value.to_dict("records")
    assert (off["Values correct"], on["Values correct"]) == ("62% (5 of 8)", "88% (7 of 8)")
    assert (off["Cost per 1,000 receipts"], off["Time per receipt"]) == ("$1.20", "6 s")
    assert "fixed: **2**" in page_text(page)
    assert "hid a mistake: **1**" in page_text(page)


def test_models_are_compared_on_the_same_receipts_without_the_agent(open_accuracy):
    page = open_accuracy(
        ("Mistral-Small-3.2-24B-Instruct-2506", [saved_document("nl-01", 4, 1)]),
        ("gpt-4.1-mini", [saved_document("nl-01", 4, 3), saved_document("nl-02", 0, 0)]),
    )
    rows = page.dataframe[2].value.to_dict("records")
    assert [(r["Model"], r["Values correct"]) for r in rows] == [
        ("Mistral-Small-3.2-24B-Instruct-2506", "25% (1 of 4)"), ("gpt-4.1-mini", "75% (3 of 4)")]


def test_changes_by_the_repair_agent_are_shown(app):
    app.run()
    app.selectbox(key="sample").set_value("buurtwinkel").run()
    amount = app.session_state.doc.line_items[0].line_total
    amount.before, amount.source = "2,85", Source.REPAIR
    app.run()
    shown = " ".join(c.value for c in app.caption).replace("\\", "")
    assert "Row 1, line total: was 2,85, now 2,58 by the repair agent" in shown


def test_number_of_hidden_details_is_shown(app):
    app.run()
    assert not [c for c in app.caption if "hidden before" in c.value]
    app.session_state.hidden = 3
    app.run()
    assert [c for c in app.caption if "3 personal details hidden before" in c.value]
