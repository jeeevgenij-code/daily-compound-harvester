#!/usr/bin/env bash
set -e
PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_ROOT"

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
. .venv/bin/activate

pip install --upgrade pip
pip install -r backend/requirements.txt

echo "Starting server on 0.0.0.0:8000"
uvicorn backend.main:app --host 0.0.0.0 --port 8000
