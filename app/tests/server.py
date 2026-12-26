"""A PostgreSQL for the tests: the one in TEST_DATABASE_URL or a temporary one of our own."""
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy import create_engine, make_url, text


@contextmanager
def server_url() -> Iterator[str]:
    given = os.getenv("TEST_DATABASE_URL")
    if given:
        yield given
        return
    if shutil.which("initdb") is None:
        pytest.exit("Hace falta PostgreSQL: pon initdb en el PATH o define TEST_DATABASE_URL", 2)
    # A short path: Unix sockets do not admit long ones
    with tempfile.TemporaryDirectory(prefix="bib", dir="/tmp") as folder:
        data = Path(folder, "data")
        _run("initdb", "-D", data, "-U", "postgres", "-A", "trust", "-E", "UTF8", "--no-sync")
        options = f"-k {folder} -c listen_addresses='' -c fsync=off -c max_connections=60"
        _run("pg_ctl", "-D", data, "-o", options, "-l", Path(folder, "log"), "-w", "start")
        try:
            yield f"postgresql://postgres@/postgres?host={folder}"
        finally:
            _run("pg_ctl", "-D", data, "-m", "immediate", "-w", "stop")


@contextmanager
def temporary_database(server: str, name: str) -> Iterator[str]:
    name = f"{name}_{os.getpid()}"
    admin = create_engine(server, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
        try:
            yield make_url(server).set(database=name).render_as_string(hide_password=False)
        finally:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
    admin.dispose()


def _run(*command: str | Path) -> None:
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
