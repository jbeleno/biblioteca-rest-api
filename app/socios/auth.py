"""Who is calling: the dependencies that routes use to ask for a session or a role."""
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import func, select

from app.database import Db
from app.errors import Forbidden, Unauthenticated
from app.models import Sesion, Socio
from app.socios.security import hash_token

bearer = OAuth2PasswordBearer(tokenUrl="token", auto_error=False)
Token = Annotated[str | None, Depends(bearer)]


def member(db: Db, token: Token) -> Socio:
    socio = token and db.scalar(
        select(Socio)
        .join(Sesion, Sesion.socio_id == Socio.id)
        .where(Sesion.token_hash == hash_token(token), Sesion.vence_en > func.now())
    )
    if not socio:
        raise Unauthenticated("sin_sesion", "Inicia sesión: el token falta, no vale o ha vencido")
    return socio


Member = Annotated[Socio, Depends(member)]


def librarian(socio: Member) -> Socio:
    if not socio.es_bibliotecario:
        raise Forbidden("sin_permiso", "Solo un bibliotecario puede hacer esto")
    return socio


Librarian = Annotated[Socio, Depends(librarian)]
