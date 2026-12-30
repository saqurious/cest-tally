from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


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


def test_accuracy_page_opens(app):
    app.run()
    app.switch_page("accuracy.py").run()
    assert app.title[0].value == "Accuracy report"
