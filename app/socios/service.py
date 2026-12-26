"""Account use cases."""
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, delete, func, or_, select
from sqlalchemy.orm import Session

from app.common import contains
from app.config import settings
from app.errors import DomainError, Unauthenticated, conflicts
from app.models import Sesion, Socio
from app.socios.schemas import SocioCreate, TokenResponse
from app.socios.security import hash_password, hash_token, new_token, verify_password

# Verified when the email is unknown, so that both failures take the same time
NOBODY = hash_password("nobody")


def create_socio(db: Session, data: SocioCreate) -> Socio:
    socio = Socio(
        nombre=data.nombre, email=data.email, rol=data.rol, clave_hash=hash_password(data.clave)
    )
    repeated = DomainError("email_repetido", f"Ya hay un socio con el email {data.email}")
    with conflicts(db, socios_email_key=repeated):
        db.add(socio)
    return socio


def search_socios(texto: str | None) -> Select[Socio]:
    found = select(Socio).order_by(Socio.id)
    if texto:
        nombre, email = func.normalizar(Socio.nombre), func.normalizar(Socio.email)
        found = found.where(or_(contains(nombre, texto), contains(email, texto)))
    return found


def open_session(db: Session, email: str, password: str) -> TokenResponse:
    # Locked, so that a change of password waits for this session and closes it too
    found = select(Socio).where(Socio.email == email.strip().lower()).with_for_update(read=True)
    socio = db.scalar(found)
    if not verify_password(password, socio.clave_hash if socio else NOBODY) or socio is None:
        raise Unauthenticated("credenciales_invalidas", "Email o clave incorrectos")
    db.execute(delete(Sesion).where(Sesion.vence_en < func.now()))
    token, token_hash = new_token()
    lasts = timedelta(hours=settings.horas_sesion)
    db.add(Sesion(token_hash=token_hash, socio_id=socio.id, vence_en=datetime.now(UTC) + lasts))
    return TokenResponse(access_token=token, expires_in=int(lasts.total_seconds()))


def change_password(db: Session, socio: Socio, current: str, new: str) -> None:
    """Every session is closed: whoever knew the old password is left outside."""
    db.refresh(socio, with_for_update={"key_share": True})
    if not verify_password(current, socio.clave_hash):
        raise DomainError("clave_incorrecta", "La clave actual no es esa")
    socio.clave_hash = hash_password(new)
    db.execute(delete(Sesion).where(Sesion.socio_id == socio.id))


def close_session(db: Session, token: str) -> None:
    db.execute(delete(Sesion).where(Sesion.token_hash == hash_token(token)))
