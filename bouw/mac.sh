#!/bin/bash
# Bouwt de Mac-app voor het soort Mac waarop dit draait, en zet hem als .dmg in dist/. Alles wat de app nodig heeft zit erin.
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
# Syphon komt als losse kopieën binnen. macOS ondertekent een framework alleen met de officiële indeling met verwijzingen.
FW="syphon/libs/Syphon.framework"
SRC="$(uv run python -c 'import syphon, pathlib; print(pathlib.Path(syphon.__file__).parent / "libs/Syphon.framework")')"
rm -rf "$APP/Contents/Frameworks/$FW" "$APP/Contents/Resources/$FW"
mkdir -p "$APP/Contents/Frameworks/$FW/Versions"
ditto "$SRC/Versions/A" "$APP/Contents/Frameworks/$FW/Versions/A"
ln -s A "$APP/Contents/Frameworks/$FW/Versions/Current"
for n in Syphon Resources; do ln -s "Versions/Current/$n" "$APP/Contents/Frameworks/$FW/$n"; done
[ -d "$APP/Contents/Resources/syphon/libs" ] && [ ! -L "$APP/Contents/Resources/syphon" ] && ln -s "../../../Frameworks/$FW" "$APP/Contents/Resources/$FW"
# Zonder Apple-account: een handtekening zonder naam. Die is op Apple Silicon verplicht.
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"
DMG=dist/Match-cut-maker-Mac.dmg
[ "$(uname -m)" = x86_64 ] && DMG=dist/Match-cut-maker-Mac-Intel.dmg
rm -rf build/dmg "$DMG"
mkdir -p build/dmg
ditto "$APP" "build/dmg/Match cut maker.app"
ln -s /Applications build/dmg/Applications
for n in 1 2 3; do                         # hdiutil meldt soms 'resource busy'
  hdiutil create -quiet -volname "Match cut maker" -srcfolder build/dmg -fs HFS+ -format ULFO -ov "$DMG" && break
  [ $n = 3 ] && exit 1
  sleep 5
done
