#!/bin/bash
# Bouwt de Mac-app (Apple Silicon) en zet hem in dist/Match-cut-maker-Mac.dmg. Alles wat de app nodig heeft zit erin.
set -euo pipefail
cd "$(dirname "$0")/.."
export PLAYWRIGHT_BROWSERS_PATH=0          # de browser voor websites komt in het pakket zelf, en dus mee in de app
export UV_PYTHON_PREFERENCE=only-managed    # niet de Python van Homebrew, die werkt alleen op deze macOS
uv sync --locked
uv run python tools/haal_model.py
uv run playwright install --only-shell chromium
uv run python -m pytest -q
uv run pyinstaller bouw/matchcut.spec --noconfirm --log-level WARN
APP="dist/Match cut maker.app"
# Zonder Apple-account: een handtekening zonder naam. Die is op Apple Silicon verplicht.
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"
rm -rf build/dmg dist/Match-cut-maker-Mac.dmg
mkdir -p build/dmg
ditto "$APP" "build/dmg/Match cut maker.app"
ln -s /Applications build/dmg/Applications
for n in 1 2 3; do                         # hdiutil meldt soms 'resource busy'
  hdiutil create -quiet -volname "Match cut maker" -srcfolder build/dmg -fs HFS+ -format ULFO -ov dist/Match-cut-maker-Mac.dmg && break
  [ $n = 3 ] && exit 1
  sleep 5
done
