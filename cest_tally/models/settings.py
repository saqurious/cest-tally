"""Settings from environment / .env. Secrets are never given defaults."""
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    repair_enabled: bool = True
    repair_max_attempts: int = 3
    repair_cost_multiplier: float = 3.0


def get_settings() -> Settings:
    return Settings()
