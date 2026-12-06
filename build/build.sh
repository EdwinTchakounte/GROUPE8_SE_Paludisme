#!/usr/bin/env bash
# Construction de DiagPalu pour Linux. Résultat : build/dist/DiagPalu/DiagPalu
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-.venv/bin/python}"
"$PYTHON" -m PyInstaller build/diagpalu.spec --distpath build/dist --workpath build/work --noconfirm
echo "Exécutable : build/dist/DiagPalu/DiagPalu ($(du -sh build/dist/DiagPalu | cut -f1))"
