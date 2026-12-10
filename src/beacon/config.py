"""Settings, read from BEACON_* environment variables and the .env file."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]  # the project folder


class Settings(BaseSettings):
    """Every setting of the app, with defaults for local development.

    Each one can be overridden by an environment variable with the BEACON_ prefix
    (BEACON_K=3) or by the .env file. The API keys keep their usual names
    (GEMINI_API_KEY, OPENROUTER_API_KEY) and are hidden when printed.
    """

    model_config = SettingsConfigDict(
        env_prefix="BEACON_", env_file=ROOT / ".env", extra="ignore"
    )

    docs_dir: Path = ROOT / "data" / "docs"
    evals_path: Path = ROOT / "data" / "evals.jsonl"
    chroma_host: str = "localhost"
    chroma_port: int = 8001
    collection: str = "beacon"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    rerank_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"
    k: int = Field(default=5, gt=0)

    # LLMs, as "provider:model". The fallback is used when the primary is down.
    llm_primary: str = "gemini:gemini-3.5-flash-lite"
    llm_fallback: str | None = None
    ollama_base_url: str = "http://localhost:11434/v1"

    # Phoenix, for traces, like "http://localhost:6006". Tracing is off when unset.
    phoenix_url: str | None = None

    # Keys use the providers' usual names, without the BEACON_ prefix.
    gemini_api_key: SecretStr | None = Field(default=None, alias="GEMINI_API_KEY")
    openrouter_api_key: SecretStr | None = Field(
        default=None, alias="OPENROUTER_API_KEY"
    )
