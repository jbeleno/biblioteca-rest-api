"""What the circulation routes accept and return."""
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AliasPath, BaseModel, ConfigDict, Field, StringConstraints

from app.common import MAX_INTEGER, Text
from app.models import EstadoReserva

Id = Annotated[int, Field(ge=1, le=MAX_INTEGER, examples=[1])]


class EjemplarCreate(BaseModel):
    codigo: Annotated[
        Text,
        StringConstraints(max_length=40),
        Field(description="El de la etiqueta pegada al ejemplar", examples=["BIB-000123"]),
    ]


class EjemplarResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    libro_id: int = Field(examples=[1])
    codigo: str = Field(examples=["BIB-000123"])
    created_at: datetime
    baja_en: datetime | None = Field(description="Desde cuándo ya no se presta")


class PrestamoCreate(BaseModel):
    ejemplar_id: Id
    socio_id: Id


class MultaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    prestamo_id: int = Field(examples=[1])
    socio_id: int = Field(validation_alias=AliasPath("prestamo", "socio_id"), examples=[1])
    monto: Decimal = Field(description="Exacto, como texto", examples=["1500.00"])
    creada_en: datetime
    pagada_en: datetime | None


class PrestamoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    socio_id: int = Field(examples=[1])
    ejemplar_id: int = Field(examples=[1])
    codigo: str = Field(validation_alias=AliasPath("ejemplar", "codigo"), examples=["BIB-000123"])
    libro_id: int = Field(validation_alias=AliasPath("ejemplar", "libro_id"), examples=[1])
    titulo: str = Field(
        validation_alias=AliasPath("ejemplar", "libro", "titulo"),
        examples=["Cien años de soledad"],
    )
    prestado_en: datetime
    vence_el: date = Field(description="Último día para devolverlo sin multa")
    devuelto_en: datetime | None
    renovaciones: int = Field(examples=[0])
    multa: MultaResponse | None


class ReservaCreate(BaseModel):
    obra_id: Id
    socio_id: Id | None = Field(
        None, description="Para quién. Un socio solo reserva para sí y puede omitirlo"
    )


class ReservaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[1])
    obra_id: int = Field(examples=[1])
    titulo: str = Field(
        validation_alias=AliasPath("obra", "titulo"), examples=["Cien años de soledad"]
    )
    socio_id: int = Field(examples=[1])
    estado: EstadoReserva
    posicion: int | None = Field(description="Turno en la cola; solo si está en_cola")
    ejemplar_id: int | None = Field(description="El apartado para el socio, si está lista")
    lista_hasta: datetime | None = Field(description="Hasta cuándo se guarda")
    created_at: datetime
