#!/usr/bin/env bash
# Respaldo consistente de la base SQLite y los PDF: ./deploy/respaldar.sh [destino]
set -euo pipefail
DATA="${NEXO_DATA:-$HOME/.local/share/nexo}"
DEST="${1:-$HOME/respaldos-nexo}"; mkdir -p "$DEST"
STAMP="$(date +%Y%m%d-%H%M%S)"; TMP="$(mktemp -d)"
sqlite3 "$DATA/nexo.db" ".backup '$TMP/nexo.db'" 2>/dev/null || python3 -c "import sqlite3,sys;s=sqlite3.connect(sys.argv[1]);d=sqlite3.connect(sys.argv[2]);s.backup(d)" "$DATA/nexo.db" "$TMP/nexo.db"
tar -czf "$DEST/nexo-$STAMP.tar.gz" -C "$TMP" nexo.db -C "$DATA" libros portadas
rm -rf "$TMP"
echo "Respaldo: $DEST/nexo-$STAMP.tar.gz"
