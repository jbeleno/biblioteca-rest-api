"""Settings, read from the environment or ``.env``."""
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

Days = Annotated[int, Field(ge=1, le=3650)]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str = "postgresql://postgres:postgres@localhost:5435/biblioteca_db"
    zona_horaria: ZoneInfo = ZoneInfo("America/Bogota")
    horas_sesion: Annotated[int, Field(ge=1, le=8760)] = 12

    dias_prestamo: Days = 14
    max_prestamos: Annotated[int, Field(ge=1)] = 5
    max_renovaciones: Annotated[int, Field(ge=0)] = 2
    max_reservas: Annotated[int, Field(ge=1)] = 5
    dias_recogida: Days = 3
    multa_por_dia: Money = Decimal("500.00")
    multa_maxima: Money = Decimal("20000.00")


settings = Settings()
