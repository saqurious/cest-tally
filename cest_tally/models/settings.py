"""Settings from environment / .env. Secrets are never given defaults."""
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# List prices in US dollars per million input and output tokens, checked on 1 January 2027.
# GPT: OpenAI. Qwen: Alibaba Cloud, international. Mistral: DeepInfra, which hosts this model.
# The provider in use may charge something else.
PRICES = {
    "gpt-4.1-mini": (0.40, 1.60),
    "Mistral-Small-3.2-24B-Instruct-2506": (0.075, 0.20),
    "Qwen3-Next-80B-A3B-Instruct": (0.15, 1.20),
    "Qwen3.8-27B": (0.45, 3.20),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_api_key: SecretStr = SecretStr("")
    llm_base_url: str = ""
    llm_model: str = ""
    llm_extra_body: dict = {}        # provider options, such as switching thinking off
    llm_max_tokens: int = 8192       # includes thinking, if the model does that

    model_timeout_s: int = 60
    ocr_min_chars: int = 50          # below this, a PDF page is treated as a scan
    row_group_factor: float = 0.5    # fraction of a line height for grouping words into rows
    hide_personal_details: bool = True
    repair_enabled: bool = False     # on the unseen receipts it fixed nothing
    repair_max_attempts: int = 3
    repair_cost_multiplier: float = 3.0


def get_settings() -> Settings:
    return Settings()
