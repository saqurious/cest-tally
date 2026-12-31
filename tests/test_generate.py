import pytest

from cest_tally.rules.normalise import normalise
from cest_tally.rules.validation import run_checks
from evaluation.generate import PRODUCTS, VARIANTS, build


@pytest.mark.parametrize("language", PRODUCTS)
@pytest.mark.parametrize("number", range(1, len(VARIANTS) + 1))
def test_generated_answers_pass_the_checks(language, number):
    doc, _ = build(language, number)
    failed = [c.check_id for c in run_checks(normalise(doc)) if c.status == "failed"]
    assert failed == (["V-9"] if VARIANTS[number - 1].get("no_date") else [])
