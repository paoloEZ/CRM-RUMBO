#!/bin/bash
# Carga esquema_v1.sql en una base vacía y corre las pruebas de reglas (modelo de datos, sección 7).
# Uso, con el entorno de Docker levantado:
#   docker compose exec db bash /esquema/pruebas/correr.sh
# Fuera de Docker, con las variables PGHOST, PGPORT, PGUSER y PGPASSWORD:
#   ./correr.sh [base]          (por defecto: crm_pruebas)
#   SIN_PGVECTOR=1 ./correr.sh  (si el servidor no tiene pgvector)
# La base de pruebas se BORRA y se vuelve a crear. Nunca uses la base crm.
set -euo pipefail
export PGUSER="${PGUSER:-postgres}"
BASE="${1:-crm_pruebas}"
[ "$BASE" = "crm" ] && { echo "No uses la base crm para las pruebas."; exit 2; }
DIR="$(cd "$(dirname "$0")" && pwd)"
URL="$BASE"

psql -d postgres -q -c "DROP DATABASE IF EXISTS \"$BASE\"" -c "CREATE DATABASE \"$BASE\""
ESQUEMA="$DIR/../esquema_v1.sql"
if [ "${SIN_PGVECTOR:-0}" = 1 ]; then
  ESQUEMA="$(mktemp)"
  sed -e 's/^CREATE EXTENSION IF NOT EXISTS vector;/-- sin pgvector/' -e 's/vector(768)/real[]/' \
      -e '/USING hnsw/d' "$DIR/../esquema_v1.sql" > "$ESQUEMA"
fi
psql -d "$URL" -q -v ON_ERROR_STOP=1 -f "$ESQUEMA" >/dev/null
echo "Esquema cargado."

# Cada archivo provoca a propósito estos rechazos; los archivos dependen de los anteriores.
fallos=0
for par in "pruebas1:11" "pruebas2:3" "pruebas3:7" "pruebas4:3" "pruebas5_cola:0" "pruebas6_informe:0"; do
  archivo="${par%%:*}"; esperados="${par##*:}"
  obtenidos=$(cd "$DIR" && psql -d "$URL" -f "$archivo.sql" 2>&1 | grep -cE "ERROR:|error:" || true)
  if [ "$obtenidos" = "$esperados" ]; then echo "ok    $archivo: $obtenidos rechazos esperados"
  else echo "FALLA $archivo: $obtenidos rechazos, se esperaban $esperados"; fallos=1; fi
done
exit $fallos
