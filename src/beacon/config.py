"""Settings: paths, model names, k."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]  # the project folder


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BEACON_")

    docs_dir: Path = ROOT / "data" / "docs"
    evals_path: Path = ROOT / "data" / "evals.jsonl"
    chroma_host: str = "localhost"
    chroma_port: int = 8001
    collection: str = "beacon"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    rerank_model: str = "Xenova/ms-marco-MiniLM-L-6-v2"
    k: int = Field(default=5, gt=0)
