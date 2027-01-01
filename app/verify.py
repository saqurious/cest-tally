"""Verify & Audit page."""
import re
from pathlib import Path

import pandas as pd
import pypdfium2
import state
import streamlit as st

from cest_tally.models.schema import Source
from cest_tally.reading.pdf import render_pages
from cest_tally.rules.validation import calculated_total


def plain(text: str) -> str:
    """Escape Markdown, so text from a document is shown but never interpreted."""
    return re.sub(r"([\\`*_{}\[\]()<>#+\-.!|$:~])", r"\\\1", text)


def warn(reason: str) -> None:
    st.markdown(f":orange[⚠ {plain(reason)}]")


def show_repair(field, place: str = "") -> None:
    if field.source == Source.REPAIR:
        change = f"was {field.before}, now {field.printed or 'empty'}" if field.before else "added"
        st.caption(plain(f"↻ {place}{change} by the repair agent"))


doc = st.session_state.doc
file_name = st.session_state.file_name

badge = '<span class="status-badge">Not read yet</span>'
if doc:
    failed = [c for c in doc.checks if c.status == "failed"]
    skipped = sum(c.status == "skipped" for c in doc.checks)
    unread = [
        field for name in state.TABLES for row in getattr(doc, name) for _, field in row
        if getattr(field, "flag", None)
    ] + [getattr(doc, name) for _, name, _ in state.FIELDS if getattr(doc, name).flag]
    passed = len(doc.checks) - len(failed) - skipped
    text = f"{passed} of {len(doc.checks)} checks passed"
    if skipped:
        text += f", {skipped} skipped"
    if st.session_state.confirmed:
        badge = f'<span class="verified-badge">Verified • {text}</span>'
    else:
        label = "Needs review" if failed or unread else "Ready to confirm"
        badge = f'<span class="status-badge">{label} • {text}</span>'

header_left, header_right = st.columns([3, 1])
with header_left:
    st.markdown(
        f'<h1 style="margin-bottom:0; display:inline;">Verify Receipt</h1>{badge}',
        unsafe_allow_html=True,
    )
    st.caption(plain(file_name))
    if hidden := st.session_state.hidden:
        st.caption(f"🔒 {hidden} personal detail{'s' if hidden > 1 else ''} hidden before the text went to the model")
if doc:
    with header_right:
        st.write("")
        if st.button(
            "Confirm",
            type="primary",
            width="stretch",
            disabled=bool(failed or unread or st.session_state.confirmed),
            help="Available when no check fails and every value could be read.",
        ):
            st.session_state.confirmed = True
            st.rerun()

    symbol = "€" if doc.currency.value == "EUR" else f"{doc.currency.value or ''} "
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Amount", plain(symbol + state.display(doc.total)) if doc.total.value is not None else "—")
    m2.metric("VAT", plain(symbol + state.display(doc.total_vat)) if doc.total_vat.value is not None else "—")
    m3.metric("Merchant", plain(state.display(doc.seller)) or "—")
    m4.metric("Date", plain(state.display(doc.document_date)) or "—")

st.divider()
left_col, right_col = st.columns([1, 1.15], gap="large")

with left_col:
    st.subheader("Document Preview")
    with st.container(border=True):
        if Path(file_name).suffix.lower() == ".pdf":
            try:
                for image in render_pages(st.session_state.file, dpi=150):
                    st.image(image, width="stretch")
            except pypdfium2.PdfiumError:
                st.error("This PDF is damaged or locked, so it can't be opened.")
        else:
            st.image(st.session_state.file, width="stretch")

with right_col:
    st.subheader("Extracted Data")
    if doc is None:
        if not st.session_state.rejection:
            state.read_upload()
            st.rerun()
        st.error(st.session_state.rejection)
        st.stop()

    version = st.session_state.version
    with st.form(f"edit_{version}"):
        texts = {}
        for start in range(0, len(state.FIELDS), 3):
            for column, (label, name, _) in zip(st.columns(3), state.FIELDS[start:start + 3]):
                field = getattr(doc, name)
                with column:
                    texts[name] = st.text_input(
                        label, state.display(field), key=f"{name}_{version}"
                    )
                    show_repair(field)
                    if field.flag:
                        warn(field.flag)
                    for check in failed:
                        if name in check.fields:
                            warn(check.reason)

        calculated = calculated_total(doc)
        if any(c.check_id == "V-2" for c in failed):
            printed, added = st.columns(2)
            printed.metric("Printed total", plain(symbol + state.display(doc.total)))
            added.metric("Calculated total", plain(f"{symbol}{calculated:.2f}"))

        tables = {}
        for name, (title, _, columns) in state.TABLES.items():
            st.markdown(f"**{title}**")
            tables[name] = st.data_editor(
                pd.DataFrame(state.table_rows(doc, name), columns=[c[0] for c in columns], dtype=str),
                num_rows="dynamic",
                width="stretch",
                hide_index=True,
                key=f"{name}_{version}",
            )
            for check in failed:
                if check.fields and all(f.startswith(name) for f in check.fields):
                    warn(check.reason)
            for number, row in enumerate(getattr(doc, name), 1):
                for label, field, _ in columns:
                    show_repair(getattr(row, field), f"Row {number}, {label.lower()}: ")
                    if getattr(row, field).flag:
                        warn(f"Row {number}, {label.lower()}: could not be read")

        if st.form_submit_button("Recheck", width="stretch"):
            state.recheck(texts, tables)
            st.rerun()

    status = "verified" if st.session_state.confirmed else "needs_review"
    stem = f"{Path(file_name).stem}_{status}"
    b1, b2 = st.columns(2)
    b1.download_button(
        "Download JSON", state.to_json(doc, status), f"{stem}.json", "application/json",
        width="stretch",
    )
    b2.download_button(
        "Download CSV", state.to_csv(doc), f"{stem}.csv", "text/csv", width="stretch"
    )
