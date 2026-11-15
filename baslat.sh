#!/usr/bin/env bash
# Ambient Atolye'yi acar: http://localhost:8765
cd "$(dirname "$0")"
[ -d .venv ] || { echo "Once ./kur.sh calistir."; exit 1; }
. .venv/bin/activate
python -m ambient arayuz "$@"
