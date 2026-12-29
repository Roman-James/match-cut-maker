#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
command -v uv >/dev/null || { echo "Installeer eerst uv: https://docs.astral.sh/uv/"; read -r; exit 1; }
uv run --no-dev python tools/haal_model.py && uv run --no-dev python start.py "$@"
