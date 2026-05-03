"""Configuración central. Carga .env y expone settings tipados."""
import os
from functools import lru_cache
from urllib.parse import quote_plus

from dotenv import load_dotenv, find_dotenv
from pydantic import BaseModel

load_dotenv(find_dotenv())


class Settings(BaseModel):
    # OpenAI
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    llm_fast_model: str = os.getenv("LLM_FAST_MODEL", "gpt-4o-mini")
    llm_smart_model: str = os.getenv("LLM_SMART_MODEL", "gpt-4.1")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

    # Tavily
    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "")

    # Postgres (Supabase)
    db_user: str = os.getenv("DB_USER", "postgres")
    db_password: str = os.getenv("DB_PASSWORD", "")
    db_host: str = os.getenv("DB_HOST", "")
    db_port: str = os.getenv("DB_PORT", "5432")
    db_name: str = os.getenv("DB_NAME", "postgres")

    # Supabase admin
    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_service_key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

    agent_timezone: str = os.getenv("AGENT_TIMEZONE", "America/Argentina/Buenos_Aires")

    @property
    def database_url(self) -> str:
        return (
            f"postgresql://{self.db_user}:{quote_plus(self.db_password)}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
