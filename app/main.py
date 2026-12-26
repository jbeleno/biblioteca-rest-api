"""FastAPI entrypoint. The schema is Alembic's job: run ``alembic upgrade head`` first."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.catalogo.router import router as catalogo
from app.circulacion.router import router as circulacion
from app.database import Db
from app.errors import install_handlers, problems
from app.socios.router import router as socios

app = FastAPI(
    title="Biblioteca API",
    description=(
        "Catálogo, ejemplares, préstamos, reservas en cola y multas de una biblioteca. "
        "Consultar el catálogo es público; lo demás pide sesión (`POST /token`). "
        "Los errores siguen el RFC 9457: el campo `type` identifica cada caso."
    ),
    version="3.0.0",
)
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)
install_handlers(app)
app.include_router(catalogo)
app.include_router(circulacion)
app.include_router(socios)


@app.get("/health", responses=problems(503), tags=["Health"])
def health_check(db: Db) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "healthy", "message": "API is running"}
