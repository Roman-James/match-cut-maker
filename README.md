# Match cut maker

Maakt van losse afbeeldingen een live match cut: elke cut springt naar een ander beeld, maar de hoofdvorm blijft op dezelfde plek en even groot staan.

## Starten

- **Windows:** installeer met `dist\Match cut maker installeren.exe`, of dubbelklik op `Start op Windows.bat`.
- **Mac:** kopieer deze map (zonder `.venv`, `build` en `dist`) en voer in Terminal `bash "Start op Mac.command"` uit in deze map. Hiervoor is [uv](https://docs.astral.sh/uv/) nodig, en Chrome of Edge om websites uit te lezen. De Mac-versie is nog niet op een Mac getest.

## Toetsen

| Toets | Wat het doet |
| --- | --- |
| F11 | volledig scherm aan of uit (Escape sluit het ook) |
| 1 | naar Beelden |
| 2 | naar Live |

In een invoerveld, zoals de link, typ je gewoon cijfers.

## Onderdelen

| Bestand | Taak |
| --- | --- |
| `matchcut/segment.py` | hoofdvorm vinden (BiRefNet lite, anders grote vlakken) |
| `matchcut/shapes.py` | vormen vergelijken, uitlijnen en op volgorde zetten |
| `matchcut/library.py` | inlezen, analyseren en resultaten bewaren in `~/.matchcutmaker` |
| `matchcut/engine.py` | live beeld in OpenGL, in een eigen proces |
| `matchcut/output.py` | Spout en Syphon, onder de naam `MatchCut` |
| `matchcut/recorder.py` | video via FFmpeg |
| `matchcut/scrape.py` | beelden van een webpagina halen |
| `matchcut/app.py`, `matchcut/ui/` | venster, koppeling en UI |

## Ontwikkelen

```
uv sync
uv run python tools/haal_model.py
uv run pytest
uv run pyinstaller bouw/matchcut.spec --noconfirm
```

Het installatiebestand voor Windows komt uit Inno Setup met `bouw/installatie.iss`.
Het model BiRefNet lite heeft een MIT-licentie. `tools/haal_testbeelden.py` haalt vrije testfoto's op; makers en licenties staan daarna in `testbeelden/bronnen.json`.
