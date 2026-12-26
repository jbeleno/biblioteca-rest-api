"""Settings, read from the environment or ``.env``."""
from typing import Annotated

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "postgresql://postgres:postgres@localhost:5435/biblioteca_db"
    horas_sesion: Annotated[int, Field(ge=1)] = 12


settings = Settings()
