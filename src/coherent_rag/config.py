"""Runtime settings loaded from environment (and optional .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DEFAULT_DB_PATH = Path("data/registry.sqlite")


@dataclass(frozen=True)
class Settings:
    workhorse_model: str = "deepseek-v4.1-flash"
    oracle_model: str = "claude-opus-5-5"
    max_spend_usd: float = 5.0
    db_path: Path = DEFAULT_DB_PATH

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            workhorse_model=os.getenv("COHERENT_RAG_WORKHORSE_MODEL", cls.workhorse_model),
            oracle_model=os.getenv("COHERENT_RAG_ORACLE_MODEL", cls.oracle_model),
            max_spend_usd=float(
                os.getenv("COHERENT_RAG_MAX_SPEND_USD", str(cls.max_spend_usd))
            ),
            db_path=Path(os.getenv("COHERENT_RAG_DB_PATH", str(DEFAULT_DB_PATH))),
        )
