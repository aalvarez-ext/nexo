#!/usr/bin/env bash
# Instala NEXO como servicio systemd de Ubuntu.
#   ./deploy/instalar.sh              compila e instala (pide sudo solo para la unidad)
#   NEXO_PORT=8770 NEXO_HOST=127.0.0.1 NEXO_DATA=~/.local/share/nexo ./deploy/instalar.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${NEXO_PORT:-8770}"
HOST="${NEXO_HOST:-127.0.0.1}"
DATA="${NEXO_DATA:-$HOME/.local/share/nexo}"
USER_NAME="$(id -un)"; GROUP_NAME="$(id -gn)"
c() { printf '\033[38;2;141;255;58m▸ %s\033[0m\n' "$*"; }

c "Entorno Python (.venv)"
if command -v uv >/dev/null; then
  [ -d "$ROOT/.venv" ] || uv venv -q "$ROOT/.venv"
  uv pip install -q --python "$ROOT/.venv/bin/python" -r "$ROOT/backend/requirements.txt"
else
  [ -d "$ROOT/.venv" ] || python3 -m venv "$ROOT/.venv"
  "$ROOT/.venv/bin/pip" install -q -r "$ROOT/backend/requirements.txt"
fi

c "Frontend Astro (npm ci && npm run build)"
( cd "$ROOT/frontend" && npm ci --silent && npm run build --silent >/dev/null )

mkdir -p "$DATA"
c "Unidad systemd → /etc/systemd/system/nexo.service (sudo)"
sed -e "s|@ROOT@|$ROOT|g" -e "s|@DATA@|$DATA|g" -e "s|@USER@|$USER_NAME|g" -e "s|@GROUP@|$GROUP_NAME|g" \
    -e "s|@HOST@|$HOST|g" -e "s|@PORT@|$PORT|g" "$ROOT/deploy/nexo.service" | sudo tee /etc/systemd/system/nexo.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now nexo.service
sudo systemctl restart nexo.service
sleep 2
if curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null; then
  c "NEXO activo en http://localhost:$PORT  (datos: $DATA)"
  echo "  Conectar Claude Code:  claude mcp add --transport http --scope user nexo http://localhost:$PORT/mcp/"
else
  echo "El servicio no respondió; revisa: journalctl -u nexo -n 50" >&2; exit 1
fi
