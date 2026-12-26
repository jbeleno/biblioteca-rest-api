#!/usr/bin/env bash
# Todo lo que tiene que pasar antes de publicar: estilo, tipos, tests con cobertura y el README en Docker.
# Necesita uv y Docker. Usa bases y contenedores propios, sin puertos fijos, y los borra al acabar.
set -euo pipefail
cd "$(dirname "$0")"

paso() {
  printf '\n— %s\n' "$*"
  "$@"
}

nombre="biblioteca-rest-api-comprobar-$$"
compose=(docker compose --project-name "$nombre" --env-file .env.example)
export DB_PORT_HOST=0 API_PORT=0
export DB_PASSWORD='cl@ve/larga' # con los signos que romperían una URL
export PGPASSWORD=$DB_PASSWORD
trap '"${compose[@]}" down --volumes --rmi local >/dev/null 2>&1 || true' EXIT

paso "${compose[@]}" up --detach --wait db
servidor=$("${compose[@]}" port db 5432)
export TEST_DATABASE_URL="postgresql://postgres@$servidor/postgres"
for python in 3.12 3.14; do
  con_python=(uv run --isolated --locked --python "$python")
  paso "${con_python[@]}" ruff check .
  paso "${con_python[@]}" mypy
  paso "${con_python[@]}" pytest --cov
done

paso "${compose[@]}" up --detach --build --wait api
api="http://$("${compose[@]}" port api 8000)"
paso "${compose[@]}" exec -T db psql -U postgres -d biblioteca_db -v ON_ERROR_STOP=1 -q <app/data/seed.sql
echo "una clave larga" |
  paso "${compose[@]}" exec -T api python -m app.cli bibliotecario "Bea Ruiz" bea@example.com
echo "Buscar «garcia» encuentra a García Márquez"
curl -fsS "$api/libros/buscar?autor=garcia" | grep -q "García Márquez"
paso curl -fsS -o /dev/null -d "username=bea@example.com&password=una clave larga" "$api/token"

printf '\nTodo en verde.\n'
