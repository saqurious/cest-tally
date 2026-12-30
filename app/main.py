"""Streamlit entry point. Two pages for the pilot: Verify & Audit, Accuracy report."""
import streamlit as st

st.set_page_config(page_title="C'est Tally", page_icon="ðŸ§¾", layout="wide")

PAGES = ["Verify & Audit", "Accuracy report"]
page = st.sidebar.radio("Page", PAGES)


def verify_and_audit() -> None:
    st.title("Verify & Audit")
    uploaded = st.file_uploader("Upload a receipt or invoice", type=["pdf", "png", "jpg", "jpeg"])
    if uploaded is None:
        st.info("Upload a document to start.")
        return
    # TODO: run the workflow, keep ONE result object in st.session_state,
    # show printed vs calculated totals separately, "x of 9 checks passed",
    # corrections re-run only Normalise -> Validate -> Finalise.
    # Never insert document text as raw HTML (escape it).
    st.warning("Workflow not wired yet.")


def accuracy_report() -> None:
    st.title("Accuracy report")
    # TODO: load results from evaluation/ and show real vs synthetic scores separately.
    st.info("No evaluation run yet.")


{"Verify & Audit": verify_and_audit, "Accuracy report": accuracy_report}[page]()
