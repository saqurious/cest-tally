from cest_tally.workflow.graph import build_graph


def test_empty_document_stops_after_three_repairs():
    result = build_graph().invoke({"source_path": "dummy.pdf"})
    assert result["failed_checks"] == ["V-9"]
    assert result["repair_attempts"] == 3
