import json

import pytest

from cest_tally.reading.pdf import read_text_layer
from cest_tally.reading.rows import rebuild_rows
from cest_tally.rules.privacy import hide_details, put_back
from cest_tally.workflow.graph import build_graph
from tests.test_graph import SAMPLES, FakeModel

IBAN = "BE68 5390 0754 7034"


def hide(*rows):
    return hide_details(list(rows))[0]


# A printed row and the personal details in it. All of them are made up.
@pytest.mark.parametrize("row, details", [
    ("Vragen? jan.peeters@voorbeeld.example", ["jan.peeters", "voorbeeld.example"]),
    ("Tel. 02 000 00 00 - www.voorbeeld.example", ["00 00"]),
    ("GSM: 0470/00.00.01", ["0470", "00.01"]),
    ("+32 470 00 00 02", ["470", "02"]),
    ("Phone (020) 7946 0000", ["7946"]),
    ("Kaartnummer: 6703 0000 0000 0001", ["6703", "0001"]),
    ("VISA **** **** **** 1234", ["1234"]),
    ("Bancontact XXXXXXXXXXXX4321", ["4321"]),
    ("Carte client n° 2930 1122", ["2930", "1122"]),
    ("Loyalty card: 99812345", ["99812345"]),
    ("Kassier: Sofie", ["Sofie"]),
    ("Votre caissière : Marie-Claire Dubois, caisse 3", ["Marie", "Dubois"]),
    ("You were served by Noor, till 3", ["Noor"]),
    ("Klant: Jan Van Damme", ["Jan", "Damme"]),
    ("Fictielaan 8, 2000 Voorbeelddorp", ["Fictielaan", "2000", "Voorbeelddorp"]),
    ("Rue de l'Exemple 12, 1000 Exempleville", ["Exemple", "1000"]),
    ("8 Fiction Road, Sampleford", ["Fiction"]),
    ("550026 - 22609813", ["550026", "22609813"]),
])
def test_detail_is_hidden(row, details):
    hidden = hide(row)[0]
    assert not [d for d in details if d in hidden], hidden


@pytest.mark.parametrize("row", [
    "1380 BONI emmental 10 tranches 250g   1   1,61   1,61",
    "26155EVERYDAY crème 30%mg brique 20cl   5   0,79   3,95",
    "B 20%   4,98   1,00   Carte   € 46,56",
    "1 234,56 19.88 4.57 103.98 12.50",
    "Mardi 15/09/2026 14:22:49",
    "17/11/202518:58",
    "9225 06-12-2026 17:19",
    "15 12 2026",
    "Kassaticket 2026000123",
    "Ticket nr. 12345678",
    "Klantenkaart: 62 punten gespaard",
    "TICKET CLIENT",
    "Aubergine 0,306 kg x 2,09   0,64",
])
def test_what_the_app_needs_stays(row):
    assert hide(row) == [row]


def test_vat_number_is_not_taken_for_an_iban():
    rows, _, needed = hide_details(["TVA BE0000000097", f"IBAN {IBAN}"])
    assert rows == ["TVA BE[NUMBER]", "IBAN [IBAN1]"]
    assert needed == {"[IBAN1]": IBAN}


def test_mark_is_never_used_as_a_value():
    assert put_back("[NUMBER]", {"[IBAN1]": IBAN}) is None
    assert put_back("[IBAN1]", {"[IBAN1]": IBAN}) == IBAN


def test_name_under_its_label_is_hidden():
    assert hide("Votre caissier :", "Ve   08.30 - 21.00   Dan")[1] == "Ve   08.30 - 21.00   [NAME]"


def test_town_under_the_street_is_hidden():
    assert hide("Ch. de Exemple 882", "1140 Evere") == ["[ADDRESS]", "[ADDRESS]"]


@pytest.mark.parametrize("path", sorted(SAMPLES.glob("*.pdf")), ids=lambda p: p.stem)
def test_no_expected_value_of_the_synthetic_receipts_is_hidden(path):
    rows = [row for words in read_text_layer(path.read_bytes(), 50) for row in rebuild_rows(words, 0.5)]
    hidden, _, needed = hide_details(rows)
    before, after = ("".join(" ".join(r).split()) for r in (rows, hidden + list(needed.values())))

    def printed(part):
        if isinstance(part, dict):
            yield from [part["printed"]] if part.get("printed") else []
            part = list(part.values())
        if isinstance(part, list):
            for inner in part:
                yield from printed(inner)

    expected = json.loads(path.with_suffix(".expected.json").read_text("utf-8"))
    for value in printed(expected):
        value = "".join(value.split())
        assert after.count(value) or not before.count(value), value


def receipt_reply(**fields):
    return json.dumps({"document_type": "receipt"} | fields)


def test_model_never_sees_the_iban_but_the_result_holds_it(monkeypatch):
    monkeypatch.setenv("REPAIR_ENABLED", "true")
    model = FakeModel(receipt_reply(iban={"text": "[IBAN1]", "row": 1}))
    result = build_graph(model).invoke({"file": (SAMPLES / "nl-03.pdf").read_bytes(), "file_name": "a.pdf"})
    assert result["document"].iban.value == IBAN.replace(" ", "")
    assert len(model.prompts) > 1  # the repair agent was asked too
    for prompt in model.prompts:
        assert "7034" not in prompt
        assert "Noor" not in prompt
    assert result["hidden_details"] == 3  # address, phone number and name


def test_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("HIDE_PERSONAL_DETAILS", "false")
    model = FakeModel(receipt_reply())
    build_graph(model).invoke({"file": (SAMPLES / "nl-03.pdf").read_bytes(), "file_name": "a.pdf"})
    assert "Noor" in model.prompts[0]


