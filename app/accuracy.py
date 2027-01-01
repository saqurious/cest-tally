"""Accuracy report page. It only shows saved test reports and never starts a test run."""
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from cest_tally.models.settings import PRICES
from evaluation.run_eval import SETS, repair_effect

SET_NAMES = {"real": "Real receipts", "synthetic": "Synthetic receipts", "final": "Final score"}
LANGUAGES = {"nl": "Dutch", "fr": "French", "en": "English"}
QUALITIES = {"pdf": "PDFs", "scan": "Scans and photos"}
GROUPS = ["Header", "Totals and VAT", "Line items", "Payment details"]
# Percent correct, from the business requirements
TARGETS = {
    "pdf": {"Header": 95, "Totals and VAT": 95, "Line items": 90},
    "scan": {"Header": 85, "Totals and VAT": 85, "Line items": 70},
}
GREEN, INK, GRID = "#2D6A4F", "#4B5563", "#E5E2D9"


def load_reports(name: str) -> dict[Path, dict]:
    """Saved reports of one test set, newest first."""
    paths = SETS[name][1].glob(f"{name}-*-prompt*-????-??-??-????*.json")
    reports = {path: json.loads(path.read_text("utf-8")) for path in paths}
    return dict(sorted(reports.items(), key=lambda r: r[1]["date"], reverse=True))


def model_name(report: dict) -> str:
    return report["model"].split("/")[-1]


def count(documents: list[dict], group: str | None = None) -> tuple[int, int]:
    """Correct values and all values."""
    scores = [s for d in documents for s in d["scores"] if group in (None, s["group"])]
    return sum(s["outcome"] == "correct" for s in scores), len(scores)


def percent(documents: list[dict], group: str | None = None) -> float | None:
    correct, total = count(documents, group)
    return 100 * correct / total if total else None


def share(documents: list[dict], group: str | None = None) -> str:
    correct, total = count(documents, group)
    return f"{100 * correct / total:.0f}% ({correct} of {total})" if total else "–"


def wrong(documents: list[dict]) -> list[dict]:
    return [d for d in documents if any(s["outcome"] != "correct" for s in d["scores"])]


def unflagged(documents: list[dict]) -> int:
    return sum(not d["failed_checks"] and not d.get("rejection") for d in wrong(documents))


def cost(documents: list[dict], model: str, repairs: bool = True) -> float | None:
    """List price in dollars for 1,000 receipts."""
    if model not in PRICES:
        return None
    price_in, price_out = PRICES[model]
    total = 0
    for d in documents:
        total += d["input_tokens"] * price_in + d["output_tokens"] * price_out
        if repairs:
            total += d.get("repair_input_tokens", 0) * price_in
            total += d.get("repair_output_tokens", 0) * price_out
    return total / 1_000_000 / len(documents) * 1000


def dollars(amount: float | None) -> str:
    return "–" if amount is None else f"${amount:.2f}"


def average_time(documents: list[dict], repairs: bool = True) -> str:
    seconds = sum(d["seconds"] for d in documents)
    if not repairs:
        seconds -= sum(a["seconds"] for d in documents for a in d["attempts"])
    return f"{seconds / len(documents):.0f} s"


def table(rows: list[dict]) -> None:
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def style(chart):
    return (
        chart.configure_view(stroke=None)
        .configure_axis(gridColor=GRID, domainColor=GRID, tickColor=GRID,
                        labelColor=INK, titleColor=INK, titleFontWeight="normal")
        .configure_text(font="Source Sans")
        .configure_header(labelColor=INK, labelFontSize=13, labelFontWeight="bold", title=None)
    )


def target_chart(documents: list[dict]) -> None:
    rows = [
        {"Quality": QUALITIES[quality], "Field group": group, "Target": target,
         "Correct": percent(part, group), "Counted": share(part, group)}
        for quality, targets in TARGETS.items()
        if (part := [d for d in documents if d["quality"] == quality])
        for group, target in targets.items()
    ]
    tooltip = ["Quality", "Field group", alt.Tooltip("Counted", title="Correct"),
               alt.Tooltip("Target", title="Target, %")]
    base = alt.Chart().encode(y=alt.Y("Field group:N", sort=GROUPS, title=None), tooltip=tooltip)
    bars = base.mark_bar(size=18, color=GREEN, cornerRadiusEnd=4).encode(
        x=alt.X("Correct:Q", scale=alt.Scale(domain=[0, 110]), title="Values correct, %",
                axis=alt.Axis(values=[0, 25, 50, 75, 100])))
    labels = base.mark_text(align="left", color=INK).encode(
        x=alt.datum(102), text=alt.Text("Correct:Q", format=".0f"))
    targets = base.mark_tick(color="#B45309", thickness=3, size=28, opacity=1).encode(x="Target:Q")
    chart = alt.layer(bars, targets, labels, data=pd.DataFrame(rows)).properties(
        width=380, height=130)
    st.altair_chart(style(chart.facet(column=alt.Column("Quality:N"))), theme=None)
    st.caption("The orange line is the target. Targets are proposals until the final score.")


def model_chart(rows: list[dict]) -> None:
    highest = max(row["Dollars"] or 0 for row in rows)
    base = alt.Chart(pd.DataFrame(rows)).encode(
        x=alt.X("Dollars:Q", title="Cost per 1,000 receipts, $", axis=alt.Axis(tickCount=6),
                scale=alt.Scale(domain=[0, highest * 1.25])),
        y=alt.Y("Percent:Q", title="Values correct, %", scale=alt.Scale(zero=False, padding=25)),
        tooltip=["Model", "Values correct", "Cost per 1,000 receipts", "Time per receipt"],
    )
    points = base.mark_circle(size=140, color=GREEN, opacity=1)
    names = base.mark_text(align="left", dx=12, color=INK, fontSize=12).encode(text="Model")
    st.altair_chart(style((points + names).properties(height=280)), theme=None, width="stretch")


def compare_models(reports: dict[Path, dict], chosen: dict) -> None:
    """Every model on the receipts that all of them have read, without repairs."""
    by_model: dict[str, dict[str, dict]] = {}
    for report in reversed(reports.values()):  # a newer result replaces an older one
        if report["prompt_version"] == chosen["prompt_version"]:
            found = by_model.setdefault(model_name(report), {})
            for d in report["documents"]:
                found[d["name"]] = d | {"scores": d.get("before_repair", d)["scores"]}
    shared = set.intersection(*(set(found) for found in by_model.values()))
    if len(by_model) < 2 or not shared:
        st.info("Appears when at least two models have read the same receipts "
                "with the same instructions.")
        return
    rows = []
    for model, found in by_model.items():
        documents = [found[name] for name in shared]
        rows.append({
            "Model": model,
            "Values correct": share(documents),
            "Cost per 1,000 receipts": dollars(cost(documents, model, repairs=False)),
            "Time per receipt": average_time(documents, repairs=False),
            "Percent": percent(documents),
            "Dollars": cost(documents, model, repairs=False),
        })
    st.caption(f"The same {len(shared)} receipts for each model, without the repair agent.")
    model_chart(rows)
    rows.sort(key=lambda row: row["Dollars"] or 0)
    table([{k: v for k, v in row.items() if k not in ("Percent", "Dollars")} for row in rows])


st.title("Accuracy report")
available = {name: reports for name in SET_NAMES if (reports := load_reports(name))}
if not available:
    st.info("No test report yet. Scores will appear here after the first accuracy test.")
    st.stop()

left, right = st.columns([1, 1.3])
with left:
    set_name = st.segmented_control("Test set", list(available), format_func=SET_NAMES.get,
                                    default=next(iter(available)), required=True)
reports = available[set_name]
with right:
    path = st.selectbox("Test run", list(reports), format_func=lambda p: (
        f"{reports[p]['date'].replace('T', ' ')}, {model_name(reports[p])}, "
        f"{len(reports[p]['documents'])} receipts"))
report = reports[path]
documents, model = report["documents"], model_name(report)
repaired = bool(report.get("repair_version"))

st.caption(
    f"Model {model}, instructions version {report['prompt_version']}, "
    f"repair agent {'on' if repaired else 'off'}. "
    f"{len(documents)} of {report['receipts']} receipts tested."
)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Values correct", f"{percent(documents):.1f}%")
m2.metric("Receipts without mistakes", f"{len(documents) - len(wrong(documents))} of {len(documents)}")
m3.metric("Mistakes not flagged", f"{unflagged(documents)} receipts")
m4.metric("Cost per 1,000 receipts", dollars(cost(documents, model)))
st.caption(f"Average time per receipt: {average_time(documents)}. Cost uses the list price of the "
           "model's maker, so your provider may charge something else.")

st.subheader("Compared with the targets")
target_chart(documents)

st.subheader("By language and quality")
parts = {"All receipts": documents}
for key, names in (("language", LANGUAGES), ("quality", QUALITIES)):
    parts |= {label: [d for d in documents if d[key] == value] for value, label in names.items()}
table([
    {"Receipts": f"{label} ({len(part)})", "All values": share(part)}
    | {group: share(part, group) for group in GROUPS}
    for label, part in parts.items() if part
])

st.subheader("With and without the repair agent")
if repaired:
    before = [d | d["before_repair"] for d in documents]
    timed = all("seconds" in a for d in documents for a in d["attempts"])
    table([
        {"Repair agent": name, "Values correct": share(part),
         "Receipts with mistakes": len(wrong(part)), "Of which not flagged": unflagged(part),
         "Cost per 1,000 receipts": dollars(cost(documents, model, on)),
         "Time per receipt": average_time(documents, on) if on or timed else "–"}
        for name, part, on in (("Off", before, False), ("On", documents, True))
    ])
    tried, fixed, broken, hidden = repair_effect(documents)
    st.markdown(f"The agent worked on {tried} receipts. Mistakes fixed: **{fixed}**. "
                f"Mistakes it made: **{broken}**. "
                f"Receipts where it hid a mistake: **{hidden}**.")
else:
    st.info("The repair agent was off in this test run.")

st.subheader("Models compared")
compare_models(reports, report)

st.subheader("Mistakes")
mistakes = [
    {"Receipt": d["name"], "Field": s["field"].replace("_", " "), "Type": s["outcome"],
     "Receipt flagged": "yes" if d["failed_checks"] or d.get("rejection") else "no",
     "Expected": s["expected"] or "–", "Read": s["actual"] or "–"}
    for d in documents for s in d["scores"] if s["outcome"] != "correct"
]
if mistakes:
    types = pd.Series([m["Type"] for m in mistakes]).value_counts()
    st.caption(", ".join(f"{number} {kind}" for kind, number in types.items()))
    table(mistakes)
else:
    st.success("No mistakes in this test run.")
