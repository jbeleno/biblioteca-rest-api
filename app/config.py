"""Settings, read from the environment or ``.env``."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "postgresql://postgres:postgres@localhost:5435/biblioteca_db"


settings = Settings()
