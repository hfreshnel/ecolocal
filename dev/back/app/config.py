"""Settings read from the environment. Secrets never live in the repository (see docs/DECISIONS.md, D26)."""
import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    admin_key: str | None


@lru_cache
def get_settings() -> Settings:
    env_file = os.getenv("RIVEO_ENV_FILE")
    if env_file:
        load_dotenv(env_file, override=False)
    return Settings(
        database_url=os.getenv("DATABASE_URL"),
        admin_key=os.getenv("RIVEO_ADMIN_KEY"),
    )
