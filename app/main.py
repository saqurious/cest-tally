import base64
from pathlib import Path

import state
import streamlit as st

APP = Path(__file__).parent
LOGO = APP / "logo_small.png"
FONT = APP / "source-serif-4-bold.woff2"


def embed(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


st.set_page_config(
    page_title="C'est Tally — Paper in. Proof out.",
    page_icon=str(LOGO),
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS for the Warm Editorial Accounting look
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 3.5rem;
            padding-bottom: 2rem;
        }
        [data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E5E2D9;
            padding: 1rem 1.2rem;
            border-radius: 10px;
            box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
        }
        [data-testid="stMetricLabel"] {
            color: #6B7280;
            font-size: 0.85rem;
            font-weight: 500;
        }
        [data-testid="stMetricValue"] {
            color: #1F2937;
            font-size: 1.6rem;
            font-weight: 700;
        }
        .status-badge, .verified-badge {
            display: inline-block;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            margin-left: 0.5rem;
            vertical-align: middle;
        }
        .status-badge {
            background-color: #FEF3C7;
            color: #B45309;
            border: 1px solid #FDE68A;
        }
        .verified-badge {
            background-color: #ECFDF5;
            color: #1B4332;
            border: 1px solid #A7F3D0;
        }
        hr {
            border-color: #E5E2D9;
            margin: 1.2rem 0;
        }
        [data-testid="stSidebar"] {
            border-right: 1px solid #E5E2D9;
        }
        .brand {
            display: flex;
            align-items: center;
            gap: 0.75rem;
            margin-top: -2rem;
        }
        .brand img {
            width: 48px;
        }
        .brand-name {
            color: #1B4332;
            font-family: "Source Serif 4", Georgia, serif;
            font-size: 1.5rem;
            font-weight: 700;
            line-height: 1.2;
        }
        .brand-tagline {
            color: #4B5563;
            font-size: 0.85rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

pages = [
    st.Page("verify.py", title="Verify & Audit", default=True),
    st.Page("accuracy.py", title="Accuracy report"),
    st.Page("connection.py", title="Connection"),
]
current = st.navigation(pages, position="hidden")

with st.sidebar:
    st.markdown(
        f"""
        <style>
            @font-face {{
                font-family: "Source Serif 4";
                font-weight: 700;
                src: url(data:font/woff2;base64,{embed(FONT)});
            }}
        </style>
        <div class="brand">
            <img src="data:image/png;base64,{embed(LOGO)}" alt="">
            <div>
                <div class="brand-name">C’est Tally</div>
                <div class="brand-tagline">Paper in. Proof out.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()
    for page in pages:
        st.page_link(page)
    st.divider()
    st.file_uploader(
        "Upload a till receipt",
        type=["png", "jpg", "jpeg", "pdf"],
        max_upload_size=10,
        key="upload",
        on_change=state.open_upload,
    )
    st.selectbox("Or open a sample", state.SAMPLES, key="sample", on_change=state.open_sample)

if "file_name" not in st.session_state:
    state.open_sample()

current.run()
