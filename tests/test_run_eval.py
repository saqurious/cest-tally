import json
import shutil
import sys

import pytest

from evaluation import run_eval
from tests.test_graph import SAMPLES


@pytest.fixture
def run(tmp_path, monkeypatch):
    """Run the command on three receipts. The model fails for the receipts in `failing`."""
    receipts = tmp_path / "receipts"
    receipts.mkdir()
    for name in ("nl-01", "nl-02", "nl-03"):
        for suffix in (".pdf", ".expected.json"):
            shutil.copy(SAMPLES / f"{name}{suffix}", receipts)
    reports = tmp_path / "reports"
    monkeypatch.setitem(run_eval.SETS, "synthetic", (receipts, reports))
    tested = []

    def command(*names, failing=()):
        def fake(graph, path):
            tested.append(path.stem)
            return {"name": path.stem, "language": "nl", "quality": "pdf", "scores": [],
                    "model_failed": path.stem in failing, "rejection": None, "failed_checks": [], "attempts": [],
                    "before_repair": {"scores": []}}

        tested.clear()
        monkeypatch.setattr(run_eval, "run_one", fake)
        monkeypatch.setattr(sys, "argv", ["run_eval", *names])
        run_eval.main()
        return sorted(tested), sorted(reports.glob("*.json"))

    return command


def test_stopped_run_continues_in_the_same_report(run):
    _, first = run(failing=("nl-03",))
    tested, second = run()
    assert tested == ["nl-03"]
    assert first == second
    assert len(json.loads(second[0].read_text("utf-8"))["documents"]) == 3


def test_named_receipts_get_their_own_report(run):
    tested, reports = run("nl-02")
    assert tested == ["nl-02"]
    assert reports[0].stem.endswith("-selected")
    tested, reports = run()
    assert len(tested) == 3
    assert len(reports) == 2
