"""The single place that talks to the model API (OpenAI-compatible endpoint).

Changing provider means changing .env, not the workflow. Never log prompts or
document content.
"""
from dataclasses import dataclass

from cest_tally.models.settings import Settings, get_settings


@dataclass
class Reply:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client = None

    def _get(self):
        if self._client is None:
            from openai import OpenAI  # imported lazily so tests run without a key

            key = self.settings.llm_api_key.get_secret_value()
            if not (key and self.settings.llm_base_url and self.settings.llm_model):
                raise RuntimeError("LLM_API_KEY, LLM_BASE_URL and LLM_MODEL must be set in .env")
            self._client = OpenAI(
                api_key=key,
                base_url=self.settings.llm_base_url,
                timeout=self.settings.model_timeout_s,
            )
        return self._client

    def complete_json(self, system: str, user: str) -> Reply:
        """Return the model's JSON text and token use. Parsing happens elsewhere."""
        resp = self._get().chat.completions.create(
            model=self.settings.llm_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format={"type": "json_object"},
            temperature=0,
            max_tokens=self.settings.llm_max_tokens,
            extra_body=self.settings.llm_extra_body,
        )
        return Reply(
            resp.choices[0].message.content or "",
            resp.usage.prompt_tokens if resp.usage else 0,
            resp.usage.completion_tokens if resp.usage else 0,
        )

    def check(self) -> Reply:
        """Connection check. Sends one made-up line and no real document."""
        return self.complete_json(
            'Copy the values exactly as printed. Reply as JSON: {"description": "", "amount": ""}',
            "HALFVOLLE MELK 1L    1,29",
        )


if __name__ == "__main__":
    reply = LLMClient().check()
    print(reply.text)
    print(f"{reply.output_tokens} output tokens")
