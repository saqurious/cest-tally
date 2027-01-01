"""Connection page. What is entered here stays in memory, for this session only."""
import json
import time
from urllib.parse import urlparse

import openai
import state
import streamlit as st
from pydantic import SecretStr

from cest_tally.models.connector import LLMClient
from cest_tally.models.settings import Settings, get_settings

LOCAL = ("localhost", "127.0.0.1", "host.docker.internal")


def problem(error: Exception) -> str:
    """The reason in words, never the provider's own text, which could repeat part of the key."""
    if isinstance(error, openai.AuthenticationError):
        return "The API key was refused."
    if isinstance(error, openai.PermissionDeniedError):
        return "Access was refused. The key may not allow this model, or a usage limit is reached."
    if isinstance(error, openai.NotFoundError):
        return "The address or the model name was not found."
    if isinstance(error, openai.RateLimitError):
        return "A usage limit is reached. Try again later."
    if isinstance(error, openai.APIConnectionError):
        return "The address could not be reached."
    if isinstance(error, openai.BadRequestError):
        return "The model did not accept the request. It may not support answers in JSON."
    return "The model answered, but not in a form that the app can use."


def entered(current: Settings) -> Settings | None:
    """The settings in the form, or None after showing what is missing."""
    url, model, key = url_text.strip(), model_text.strip(), key_text.strip()
    if not (url and model):
        st.error("Fill in the address and the model name.")
    elif not (url.startswith("https://") or urlparse(url).hostname in LOCAL):
        st.error("The address must start with https://, unless the model runs on this computer.")
    elif not key and url != current.llm_base_url:
        # A key is never sent to another address than the one it was entered for
        st.error("Enter the API key that belongs to this address.")
    elif not key and not current.llm_api_key.get_secret_value():
        st.error("Enter the API key.")
    elif not key.isascii():
        st.error("The API key holds a character that can't be part of a key. Copy it again.")
    else:
        return current.model_copy(update={
            "llm_base_url": url, "llm_model": model,
            "llm_api_key": SecretStr(key) if key else current.llm_api_key,
        })
    return None


st.title("Connection")
st.caption("The model that reads your receipts. What you enter here is kept in memory only. "
           "It is gone when you reload or close the page.")

current = state.connection()
own = "connection" in st.session_state
with st.form("connection_form"):
    url_text = st.text_input("Address (base URL)", current.llm_base_url,
                             help="The text of your receipts is sent to this address.")
    model_text = st.text_input("Model name", current.llm_model)
    has_key = bool(current.llm_api_key.get_secret_value())
    key_text = st.text_input(
        "API key", type="password", autocomplete="off",
        placeholder="Leave empty to keep the current key" if has_key else "No key set",
    )
    st.caption("⚠ The text of your receipts goes to this address. Use only a provider you trust.")
    submitted = st.form_submit_button("Test and use", type="primary")

if submitted and (settings := entered(current)):
    started = time.perf_counter()
    try:
        with st.spinner("Sending one made-up receipt line…"):
            reply = LLMClient(settings.model_copy(update={"model_timeout_s": 20})).check()
        works = json.loads(reply.text)["amount"] == "1,29"
    except (openai.OpenAIError, ValueError, KeyError, TypeError) as error:
        st.error(f"{problem(error)} Nothing was changed.")
    else:
        if works:
            st.session_state.connection = settings
            own = True
            st.success(
                f"Works. {settings.llm_model} answered in {time.perf_counter() - started:.1f} s, "
                f"with {reply.input_tokens + reply.output_tokens} tokens. "
                "It is now used for the receipts you upload."
            )
        else:
            st.error("The model answered, but did not copy the amount correctly. Nothing was changed.")

if own:
    st.caption("In use: the settings entered here.")
    if st.button("Go back to the settings in .env"):
        del st.session_state.connection
        st.rerun()
elif get_settings().llm_api_key.get_secret_value():
    st.caption("In use: the settings in .env.")
else:
    st.caption("No model is connected yet. The sample receipts work without one.")
