import json
from pathlib import Path

import httpx
import openai
import pytest
from streamlit.testing.v1 import AppTest

from cest_tally.models.connector import LLMClient, Reply

URL = "https://models.example/v1"
SECRET = "made-up-key-123"
MAIN = str(Path(__file__).parent.parent / "app" / "main.py")


@pytest.fixture
def page(monkeypatch):
    """The Connection page with settings in .env, and a list of the settings that were tested."""
    monkeypatch.setenv("LLM_BASE_URL", URL)
    monkeypatch.setenv("LLM_MODEL", "model-a")
    monkeypatch.setenv("LLM_API_KEY", SECRET)
    answers = {"text": '{"description": "HALFVOLLE MELK 1L", "amount": "1,29"}', "used": []}

    def complete_json(self, system, user):
        answers["used"].append(self.settings)
        if isinstance(answers["text"], Exception):
            raise answers["text"]
        return Reply(answers["text"], 40, 20)

    monkeypatch.setattr(LLMClient, "complete_json", complete_json)
    app = AppTest.from_file(MAIN, default_timeout=30)
    app.run()
    app.switch_page("connection.py").run()
    return app, answers


def submit(app, url=URL, model="model-a", key=""):
    for box, text in zip(app.text_input, (url, model, key), strict=True):
        box.set_value(text)
    app.button[0].click().run()
    assert not app.exception


def test_key_in_env_is_never_shown(page):
    app, _ = page
    assert app.text_input[2].value == ""
    assert SECRET not in str(app.main)


def test_working_settings_are_used_for_this_session(page):
    app, _ = page
    submit(app, model="model-b", key="other-key")
    assert "Works. model-b" in app.success[0].value
    used = app.session_state.connection
    assert (used.llm_model, used.llm_api_key.get_secret_value()) == ("model-b", "other-key")
    app.button[1].click().run()
    assert "connection" not in app.session_state


def test_empty_key_keeps_the_current_one(page):
    app, answers = page
    submit(app, model="model-b")
    assert answers["used"][0].llm_api_key.get_secret_value() == SECRET


@pytest.mark.parametrize("url, reason", [
    ("https://elsewhere.example/v1", "Enter the API key that belongs"),
    ("http://models.example/v1", "must start with https"),
    ("http://localhost.example/v1", "must start with https"),
])
def test_key_is_not_sent_to_a_new_or_unsafe_address(page, url, reason):
    app, answers = page
    submit(app, url=url)
    assert reason in app.error[0].value
    assert answers["used"] == []


def refused(kind, status):
    response = httpx.Response(status, request=httpx.Request("POST", URL))
    return kind(f"Incorrect API key: {SECRET}", response=response, body=None)


@pytest.mark.parametrize("answer, reason", [
    (refused(openai.AuthenticationError, 401), "key was refused"),
    (refused(openai.NotFoundError, 404), "was not found"),
    (openai.APIConnectionError(request=httpx.Request("POST", URL)), "could not be reached"),
    ("no json", "not in a form"),
    (json.dumps({"amount": "1.30"}), "did not copy the amount"),
])
def test_failure_changes_nothing_and_shows_no_key(page, answer, reason):
    app, answers = page
    answers["text"] = answer
    submit(app, model="model-b")
    assert reason in app.error[0].value
    assert SECRET not in str(app.main)
    assert "connection" not in app.session_state


def test_upload_without_a_model_points_to_this_page(monkeypatch):
    for name in ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        monkeypatch.setenv(name, "")
    app = AppTest.from_file(MAIN, default_timeout=30)
    app.run()
    app.session_state.doc = None
    app.run()
    assert "Connection page" in app.error[0].value
