#!/usr/bin/env bash
# Trae cambios del repo, recompila y reinicia el servicio.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
git pull --ff-only
"$ROOT/.venv/bin/pip" install -q -r backend/requirements.txt 2>/dev/null || uv pip install -q --python .venv/bin/python -r backend/requirements.txt
( cd frontend && npm ci --silent && npm run build --silent >/dev/null )
sudo systemctl restart nexo.service
echo "NEXO actualizado."
