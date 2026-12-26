"""What the account routes accept and return."""
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.common import Text
from app.models import Rol


def _lower(email: str) -> str:
    return email.lower()


Password = Annotated[str, Field(min_length=10, max_length=128, examples=["una frase larga"])]


class SocioCreate(BaseModel):
    nombre: Annotated[Text, StringConstraints(max_length=200), Field(examples=["Ana Ruiz"])]
    email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            max_length=254,
            pattern=r"^[^@\s\x00]+@[^@\s\x00]+\.[^@\s\x00]+$",
        ),
        AfterValidator(_lower),
        Field(examples=["ana@example.com"]),
    ]
    clave: Password
    rol: Rol = Rol.SOCIO


class PasswordChange(BaseModel):
    clave_actual: Annotated[str, Field(max_length=128)]
    clave_nueva: Password


class SocioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    nombre: str = Field(examples=["Ana Ruiz"])
    email: str = Field(examples=["ana@example.com"])
    rol: Rol
    created_at: datetime


class TokenResponse(BaseModel):
    """RFC 6749 names, so that any OAuth2 client understands it."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Segundos", examples=[43200])
