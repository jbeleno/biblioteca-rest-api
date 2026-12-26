"""Settings, read from the environment or ``.env``."""
from decimal import Decimal
from functools import cached_property
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "postgresql://postgres:postgres@localhost:5435/biblioteca_db"
    zona_horaria: str = "America/Bogota"
    horas_sesion: Annotated[int, Field(ge=1)] = 12

    dias_prestamo: Annotated[int, Field(ge=1)] = 14
    max_prestamos: Annotated[int, Field(ge=1)] = 5
    max_renovaciones: Annotated[int, Field(ge=0)] = 2
    max_reservas: Annotated[int, Field(ge=1)] = 5
    dias_recogida: Annotated[int, Field(ge=1)] = 3
    multa_por_dia: Annotated[Decimal, Field(ge=0, decimal_places=2)] = Decimal("500.00")
    multa_maxima: Annotated[Decimal, Field(ge=0, decimal_places=2)] = Decimal("20000.00")

    @cached_property
    def zona(self) -> ZoneInfo:
        return ZoneInfo(self.zona_horaria)


settings = Settings()
