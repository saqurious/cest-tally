"""Run a set of receipts through the workflow, score them and save a report.

Each run saves its own report, named after the time it started. A run that stopped at a usage
limit is continued in the same report. Receipts named in the command get a separate report.

All synthetic receipts:  uv run python -m evaluation.run_eval
Only some:               uv run python -m evaluation.run_eval nl-01 fr-01 en-01
Real receipts:           uv run python -m evaluation.run_eval real
"""
import json
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from cest_tally.models.extraction import PROMPT_VERSION
from cest_tally.models.schema import Document
from cest_tally.models.settings import get_settings
from cest_tally.repair.agent import REPAIR_VERSION
from cest_tally.rules.normalise import normalise
from cest_tally.workflow.graph import build_graph
from evaluation.scoring import score

# Where each set and its reports are kept. Reports on real receipts stay in the private folder.
SETS = {
    "synthetic": (Path("samples/synthetic"), Path("evaluation/reports")),
    "real": (Path("private/redacted"), Path("private/reports")),
    "final": (Path("private/holdout"), Path("private/reports")),  # run once, at the end
}


def answers_for(path: Path) -> Path:
    """A scan shares its answers with the PDF of the same purchase."""
    return path.with_name(path.stem.removesuffix("-scan") + ".expected.json")


def run_one(graph, path: Path) -> dict:
    started = time.perf_counter()
    result = graph.invoke({"file": path.read_bytes(), "file_name": path.name})
    seconds = round(time.perf_counter() - started, 1)
    expected = normalise(Document.model_validate_json(
        answers_for(path).read_text("utf-8")
    ))
    first, actual = (result.get(k) or Document() for k in ("first_document", "document"))
    scores, attempts = score(expected, actual), result.get("attempts", [])
    print(f"{path.stem}  {sum(s.outcome == 'correct' for s in scores)}/{len(scores)} correct"
          f"  {seconds}s  {len(attempts)} repairs  {result.get('rejection', '')}")
    replies, repairs = result.get("replies", []), result.get("repair_replies", [])
    return {
        "name": path.stem,
        "language": expected.language,
        "quality": "scan" if path.stem.endswith("-scan") else "pdf",
        "rejection": result.get("rejection"),
        "model_failed": result.get("model_failed", False) or result.get("repair_stopped", False),
        "seconds": seconds,
        "input_tokens": sum(r.input_tokens for r in replies),
        "output_tokens": sum(r.output_tokens for r in replies),
        "failed_checks": result.get("failed_checks", []),
        "scores": [asdict(s) for s in scores],
        "before_repair": {
            "failed_checks": [c.check_id for c in first.checks if c.status == "failed"],
            "scores": [asdict(s) for s in score(expected, first)],
        },
        "attempts": [asdict(a) for a in attempts],
        "hidden_details": result.get("hidden_details", 0),
        "repair_input_tokens": sum(r.input_tokens for r in repairs),
        "repair_output_tokens": sum(r.output_tokens for r in repairs),
    }


def mistakes(scores: list[dict]) -> Counter:
    return Counter((s["field"], s["expected"] or s["actual"])
                   for s in scores if s["outcome"] != "correct")


def repair_effect(documents: list[dict]) -> tuple[int, int, int, int]:
    """Receipts the agent worked on, mistakes fixed, mistakes made, and mistakes now hidden.

    Hidden means that a receipt still has mistakes but no longer fails a check.
    """
    tried = [d for d in documents if d["attempts"]]
    fixed = broken = hidden = 0
    for document in tried:
        before = mistakes(document["before_repair"]["scores"])
        after = mistakes(document["scores"])
        fixed += (before - after).total()
        broken += (after - before).total()
        hidden += bool(after) and not document["failed_checks"]
    return len(tried), fixed, broken, hidden


def print_repairs(documents: list[dict]) -> None:
    tried, fixed, broken, hidden = repair_effect(documents)
    tokens = sum(d["repair_input_tokens"] + d["repair_output_tokens"]
                 for d in documents if d["attempts"])
    print(f"\nRepair agent, on {tried} receipts: {fixed} mistakes fixed, {broken} made, "
          f"{tokens} tokens. {hidden} receipts still have mistakes but are no longer flagged.")
    before = accuracy([d["before_repair"] for d in documents])
    print("Without the agent: " + ", ".join(f"{k} {v}" for k, v in before.items()))


def accuracy(documents: list[dict]) -> dict[str, str]:
    totals, correct = Counter(), Counter()
    for document in documents:
        for item in document["scores"]:
            totals[item["group"]] += 1
            correct[item["group"]] += item["outcome"] == "correct"
    return {group: f"{100 * correct[group] / totals[group]:.0f}%" for group in totals}


def print_summary(documents: list[dict]) -> dict:
    summary = {"all": accuracy(documents)}
    for language in sorted({d["language"] for d in documents}):
        summary[language] = accuracy([d for d in documents if d["language"] == language])
    for quality in sorted({d["quality"] for d in documents}):
        summary[quality] = accuracy([d for d in documents if d["quality"] == quality])
    print()
    print(f"{'':<6}" + "".join(f"{group:>18}" for group in summary["all"]))
    for name, groups in summary.items():
        print(f"{name:<6}" + "".join(f"{value:>18}" for value in groups.values()))
    print_repairs(documents)
    wrong = [d for d in documents if any(s["outcome"] != "correct" for s in d["scores"])]
    unflagged = [d["name"] for d in wrong if not d["failed_checks"] and not d["rejection"]]
    print(f"\n{len(wrong)} receipts with mistakes, {len(unflagged)} of them not flagged "
          f"by the checks: {', '.join(unflagged) or '-'}")
    print("\nMistakes")
    for document in documents:
        if document["rejection"]:
            print(f"{document['name']}  {document['rejection']}")
            continue
        for item in document["scores"]:
            if item["outcome"] != "correct":
                print(f"{document['name']}  {item['field']}: {item['outcome']}, "
                      f"expected {item['expected']}, got {item['actual']}")
    return summary


def main() -> None:
    names = sys.argv[1:]
    set_name = names.pop(0) if names and names[0] in SETS else "synthetic"
    folder, reports = SETS[set_name]
    settings = get_settings()
    model = settings.llm_model.split("/")[-1]
    all_paths = sorted(
        path for path in folder.glob("*")
        if path.suffix != ".json" and answers_for(path).exists()
    )
    prefix = f"{set_name}-{model}-prompt{PROMPT_VERSION}"
    report = reports / f"{prefix}-{datetime.now():%Y-%m-%d-%H%M}{'-selected' if names else ''}.json"
    done = {}
    earlier = sorted(reports.glob(f"{prefix}-????-??-??-????.json"))
    if names:
        all_paths = [p for p in all_paths if p.stem in names]
    elif earlier:
        latest = json.loads(earlier[-1].read_text("utf-8"))
        if len(latest["documents"]) < latest["receipts"]:
            report = earlier[-1]
            done = {d["name"]: d for d in latest["documents"]}
    todo = [p for p in all_paths if p.stem not in done]
    print(f"{len(done)} receipts already done, {len(todo)} to go")

    graph, limit_reached = build_graph(), False
    with ThreadPoolExecutor(max_workers=2) as pool:
        def run_unless_stopped(path: Path) -> dict | None:
            nonlocal limit_reached
            if limit_reached:
                return None
            document = run_one(graph, path)
            limit_reached = limit_reached or document["model_failed"]
            return None if document["model_failed"] else document

        for document in pool.map(run_unless_stopped, todo):
            if document:
                done[document["name"]] = document
    if not done:
        return

    documents = [done[name] for name in sorted(done)]
    summary = print_summary(documents)
    reports.mkdir(exist_ok=True)
    report.write_text(json.dumps({
        "date": datetime.now().isoformat(timespec="minutes"),
        "model": settings.llm_model,
        "extra_body": settings.llm_extra_body,
        "prompt_version": PROMPT_VERSION,
        "repair_version": REPAIR_VERSION if settings.repair_enabled else None,
        "hide_personal_details": settings.hide_personal_details,
        "receipts": len(all_paths),
        "summary": summary,
        "documents": documents,
    }, indent=2, ensure_ascii=False), "utf-8")
    print(f"\n{len(documents)} of {len(all_paths)} receipts in {report}")
    if len(documents) < len(all_paths):
        print("Run the same command again to try the rest.")


if __name__ == "__main__":
    main()
