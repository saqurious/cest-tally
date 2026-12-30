import pytest

pytest.importorskip("langgraph")

from cest_tally.workflow.graph import build_graph


def test_graph_runs_end_to_end_with_stubs():
    result = build_graph().invoke({"source_path": "dummy.pdf"})
    assert "document" in result
    assert result["failed_checks"] == []
