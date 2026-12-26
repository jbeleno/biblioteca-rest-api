"""Chores without an endpoint: ``python -m app.cli bibliotecario|caducar``."""
import argparse
import getpass
import sys

from pydantic import ValidationError

from app.circulacion.queue import expire_all
from app.database import SessionLocal
from app.errors import DomainError
from app.models import Rol
from app.socios.schemas import SocioCreate
from app.socios.service import create_socio


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    librarian = commands.add_parser("bibliotecario", help="crea una cuenta de bibliotecario")
    librarian.add_argument("nombre")
    librarian.add_argument("email")
    commands.add_parser("caducar", help="pasa el turno de las reservas que nadie recogió")
    options = parser.parse_args(arguments)

    with SessionLocal.begin() as db:
        if options.command == "caducar":
            print(f"Obras con reservas caducadas: {expire_all(db)}")
            return
        try:
            data = SocioCreate(
                nombre=options.nombre,
                email=options.email,
                clave=_ask_password(),
                rol=Rol.BIBLIOTECARIO,
            )
            print(f"Bibliotecario {create_socio(db, data).email} creado")
        except ValidationError as error:
            sys.exit("; ".join(f"{e['loc'][0]}: {e['msg']}" for e in error.errors()))
        except DomainError as error:
            sys.exit(error.detail)


def _ask_password() -> str:
    """Asked for, or read from a pipe: an argument would stay in the shell history."""
    if sys.stdin.isatty():
        return getpass.getpass("Clave (mínimo 10 caracteres): ")
    return sys.stdin.readline().rstrip("\n")


if __name__ == "__main__":
    main()
