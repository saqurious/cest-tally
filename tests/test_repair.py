import io
import json

import pytest

from cest_tally.models.connector import Reply
from cest_tally.models.schema import Source
from cest_tally.reading.pdf import render_pages
from cest_tally.rules.normalise import normalise
from cest_tally.workflow.graph import build_graph
from evaluation.generate import build
from evaluation.scoring import score
from tests.test_graph import SAMPLES, FakeModel, as_reply

# Receipt nl-01. Row 6: " 2 Jonge kaas 400g  10,98", 7: " 6 Spaghetti 500g  7,14",
# 8: " 1 Afwasmiddel 500ml  1,99", 9: "Tomaten", 10: "0,614 kg x 2,89  1,77"
FILE = (SAMPLES / "nl-01.pdf").read_bytes()
SPAGHETTI = {"description": "Spaghetti 500g", "quantity": "6", "unit_price": None, "line_total": "7,14"}


@pytest.fixture(autouse=True)
def agent_on(monkeypatch):
    monkeypatch.setenv("REPAIR_ENABLED", "true")


def first_reply(change) -> str:
    """The first reply of the model, with one mistake in it and the right row numbers."""
    reply = json.loads(as_reply(build("nl", 1)[0]))
    for row, item in enumerate(reply["line_items"], 6):
        item["row"] = row
    change(reply)
    return json.dumps(reply)


def choose(row, target="product") -> str:
    return json.dumps({"target": target, "row": row, "reason": "test"})


def run(*replies, file=FILE, name="receipt.pdf", model=None):
    model = model or FakeModel(*replies)
    return build_graph(model).invoke({"file": file, "file_name": name})


def mistakes(document) -> list:
    return [s for s in score(normalise(build("nl", 1)[0]), document) if s.outcome != "correct"]


def outcomes(result) -> list[str]:
    return [a.outcome for a in result["attempts"]]


def set_item(index, **values):
    return lambda reply: reply["line_items"][index].update(values)


def test_missed_product_is_added_in_its_place():
    result = run(first_reply(lambda r: r["line_items"].pop(1)), choose(7), json.dumps(SPAGHETTI))
    assert outcomes(result) == ["better"]
    assert result["failed_checks"] == []
    assert mistakes(result["document"]) == []
    assert result["document"].line_items[1].line_total.source == Source.REPAIR


def test_wrong_amount_is_replaced_and_the_old_one_remembered():
    result = run(first_reply(set_item(1, line_total="1,14")), choose(7), json.dumps(SPAGHETTI))
    assert mistakes(result["document"]) == []
    assert result["document"].line_items[1].line_total.before == "1,14"
    assert result["document"].line_items[1].description.source == Source.MODEL


def test_value_that_is_not_printed_is_rejected():
    invented = SPAGHETTI | {"line_total": "7,15"}
    result = run(first_reply(set_item(1, line_total="1,14")), choose(7), json.dumps(invented))
    assert outcomes(result)[0] == "not on the document"
    assert result["document"].line_items[1].line_total.printed == "1,14"
    assert "V-2" in result["failed_checks"]


def test_printed_value_that_the_answer_leaves_out_is_kept():
    tomatoes = {"description": "Tomaten", "quantity": "0,614 kg", "unit_price": None, "line_total": "1,77"}
    result = run(first_reply(set_item(3, quantity="0,641 kg")), choose(9), json.dumps(tomatoes))
    assert outcomes(result) == ["better"]
    assert result["document"].line_items[3].unit_price.printed == "2,89"
    assert mistakes(result["document"]) == []


def test_leaving_out_a_value_does_not_switch_off_a_check():
    tomatoes = {"description": "Tomaten", "quantity": None, "unit_price": None, "line_total": "1,77"}
    result = run(first_reply(set_item(3, unit_price="2,98")), choose(9), json.dumps(tomatoes))
    assert result["document"].line_items[3].quantity.printed == "0,614 kg"


def test_amount_used_twice_but_printed_once_can_be_removed():
    result = run(first_reply(set_item(1, unit_price="7,14")), choose(7), json.dumps(SPAGHETTI))
    assert outcomes(result) == ["better"]
    assert mistakes(result["document"]) == []


def test_version_that_is_not_better_is_dropped():
    cheese = {"description": "Jonge kaas 400g", "quantity": "2", "unit_price": None, "line_total": "7,14"}
    result = run(first_reply(set_item(1, line_total="1,14")), choose(6), json.dumps(cheese))
    assert outcomes(result)[0] == "no better"
    assert result["document"].line_items[0].line_total.printed == "10,98"


def test_stops_after_three_attempts_and_does_not_repeat():
    wrong = json.dumps(SPAGHETTI | {"line_total": "7,15"})
    result = run(first_reply(set_item(1, line_total="1,14")),
                 choose(7), wrong, choose(7), choose(99), choose(8))
    assert outcomes(result) == ["not on the document", "repeated", "no such row"]


def test_stops_at_the_cost_limit():
    class Costly(FakeModel):
        def complete_json(self, system, user):
            tokens = 100 if not self.prompts else 1000
            return Reply(super().complete_json(system, user).text, tokens, 0)

    wrong = json.dumps(SPAGHETTI | {"line_total": "7,15"})
    model = Costly(first_reply(set_item(1, line_total="1,14")), choose(7), wrong, choose(6), wrong)
    assert len(run(model=model)["attempts"]) == 1


def test_is_off_by_default(monkeypatch):
    monkeypatch.delenv("REPAIR_ENABLED")
    result = run(first_reply(set_item(1, line_total="1,14")), choose(7), json.dumps(SPAGHETTI))
    assert "attempts" not in result


def test_photo_is_read_again_before_the_model_is_asked_again():
    photo = io.BytesIO()
    render_pages(FILE, dpi=200)[0].convert("RGB").rotate(-1, fillcolor="white").save(photo, "JPEG")
    # The dashes above the products are not read, so every row number is one lower
    wrong = json.dumps(SPAGHETTI | {"line_total": "7,15"})
    model = FakeModel(first_reply(set_item(1, line_total="1,14")),
                      choose(6), wrong, choose(6), json.dumps(SPAGHETTI))
    result = run(model=model, file=photo.getvalue(), name="photo.jpg")
    assert [a.action for a in result["attempts"]] == ["reread", "ask_again"]
    for prompt in (model.prompts[2], model.prompts[4]):
        target = int(prompt.split("row ")[1].split(".")[0])
        assert "Spaghetti" in prompt.splitlines()[target]
    assert mistakes(result["document"]) == []


def test_answer_inside_an_extra_layer_is_used():
    result = run(first_reply(set_item(1, line_total="1,14")), choose(7), json.dumps({"product": SPAGHETTI}))
    assert outcomes(result) == ["better"]


def test_failed_check_names_the_printed_row():
    model = FakeModel(first_reply(set_item(1, line_total=None)))
    run(model=model)
    assert "line_total on printed row 7" in model.prompts[1]


def test_attempts_hold_no_document_text():
    result = run(first_reply(set_item(1, line_total="1,14")), choose(7), json.dumps(SPAGHETTI))
    assert "Spaghetti" not in str(result["attempts"])
