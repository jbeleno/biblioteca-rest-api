"""Sessions and members."""
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.common import Listing, Page, SearchText, paginate
from app.database import Db
from app.errors import problems
from app.socios import service
from app.socios.auth import Member, Token, librarian
from app.socios.schemas import PasswordChange, SocioCreate, SocioResponse, TokenResponse

router = APIRouter(responses=problems(401, 422))
staff = [Depends(librarian)]


@router.post("/token", responses=problems(400), tags=["Sesión"])
def log_in(db: Db, form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> TokenResponse:
    """`username` es el email. El token se manda en `Authorization: Bearer …`."""
    return service.open_session(db, form.username, form.password)


@router.delete("/token", status_code=status.HTTP_204_NO_CONTENT, tags=["Sesión"])
def log_out(db: Db, token: Token, _: Member) -> None:
    service.close_session(db, token or "")


@router.get("/socios/yo", response_model=SocioResponse, tags=["Socios"])
def get_me(socio: Member) -> object:
    return socio


@router.put(
    "/socios/yo/clave", status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(400, 409), tags=["Socios"],
)
def change_password(db: Db, socio: Member, change: PasswordChange) -> None:
    """Cierra todas las sesiones, también la que hace el cambio."""
    service.change_password(db, socio, change.clave_actual, change.clave_nueva)


@router.get(
    "/socios", response_model=Listing[SocioResponse],
    dependencies=staff, responses=problems(403), tags=["Socios"],
)
def list_socios(db: Db, page: Page, buscar: SearchText = None) -> dict[str, object]:
    """Busca en el nombre y en el email."""
    return paginate(db, service.search_socios(buscar), page)


@router.post(
    "/socios", response_model=SocioResponse, status_code=status.HTTP_201_CREATED,
    dependencies=staff, responses=problems(400, 403, 409), tags=["Socios"],
)
def create_socio(db: Db, socio: SocioCreate) -> object:
    return service.create_socio(db, socio)
