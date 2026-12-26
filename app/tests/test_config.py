"""Rules that cannot be met stop the API when it starts, not the first loan."""
import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("ZONA_HORARIA", "Mars/Phobos"),
        ("DIAS_PRESTAMO", "99999999"),
        ("DIAS_RECOGIDA", "9999999"),
        ("HORAS_SESION", "99999999999"),
        ("MULTA_MAXIMA", "99999999999999"),
        ("MAX_PRESTAMOS", "0"),
    ],
)
def test_impossible_rules_are_rejected_at_the_start(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError, match=name.lower()):
        Settings()
