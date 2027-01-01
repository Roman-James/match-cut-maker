<h1><img src="docs/logo.png" width="56" alt=""> Match cut maker</h1>

[English](README.md) | **Nederlands**

Maakt van een map met losse foto's een live match cut. Elke cut springt naar een ander beeld, maar de hoofdvorm blijft op dezelfde plek en even groot staan.

<p align="center"><img src="docs/demo.gif" width="560" alt="Een maan, een klok, een basketbal en een kop koffie wisselen elkaar af op precies dezelfde plek. Daarna wordt alles om de vorm zwart."></p>

<p align="center">
<a href="https://github.com/Roman-James/match-cut-maker/releases/latest/download/Match-cut-maker-Windows.exe"><img src="docs/knop-windows.svg" height="64" alt="Download voor Windows"></a>&nbsp;&nbsp;
<a href="#mac"><img src="docs/knop-mac.svg" height="64" alt="Mac: zelf starten"></a>
</p>

## Installeren

### Windows

1. Klik op **Download voor Windows** en open het bestand.
2. Windows kan melden dat het je pc heeft beschermd. Dat komt doordat het bestand niet digitaal ondertekend is. Klik op **Meer informatie** en dan op **Toch uitvoeren**.
3. Volg de stappen en start **Match cut maker** vanuit het startmenu.

Je hebt Windows 10 of 11 nodig (64 bit). Een losse videokaart maakt het analyseren van foto's veel sneller. Alle versies, met controlegetal, staan bij de [releases](https://github.com/Roman-James/match-cut-maker/releases).

### Mac

De Mac-versie is **nog niet op een Mac getest**. Er is daarom nog geen kant-en-klare app. Zelf proberen kan zo:

1. Installeer [uv](https://docs.astral.sh/uv/). Voor beelden van websites heb je ook Chrome of Edge nodig.
2. [Download de broncode](https://github.com/Roman-James/match-cut-maker/archive/refs/heads/main.zip) en pak het zipbestand uit.
3. Open Terminal, typ `cd ` met een spatie erachter, sleep de uitgepakte map in het venster en druk op Enter.
4. Voer `bash "Start op Mac.command"` uit. De eerste keer haalt dit ook de modellen op (205 MB).

Werkt het wel of juist niet? Laat het weten bij [Issues](https://github.com/Roman-James/match-cut-maker/issues).

## Zo werkt het

### 1. Kies je beelden

Sleep een map in het venster of plak een link van een website. Je ziet eerst een voorbeeld met een paar beelden, hoeveel het er zijn en hoelang het op jouw computer duurt. Je kunt ook minder beelden kiezen.

Sony RAW-foto's (.ARW) werken ook, net als gewone foto's.

![Het voorbeeldvenster, met voorbeeldfoto's, het aantal beelden en de verwachte duur](docs/preview-nl.png)

De app zoekt in elk beeld de hoofdvorm en zet beelden met dezelfde vorm bij elkaar. Per shape kies je of hij meedoet. Met **Hoe gelijk moet de vorm zijn** bepaal je hoe streng de app is. Wat niet goed past, staat onderaan en gaat vanzelf uit.

**Filters** laten screenshots, documenten en tekst, memes, wazige foto's en heel donkere foto's weg. Je zet ze los van elkaar aan of uit. Wat wegvalt blijft zichtbaar met de reden erbij, met één klik gebruik je het toch, en er wordt niets van je computer verwijderd. De filters zitten er soms naast, dus kijk even wat ze weglaten.

![Het scherm Beelden, met foto's per shape en een percentage per foto](docs/images-nl.png)

### 2. Speel de match cut live

Regel het tempo, hoe precies de vormen op elkaar liggen en in welke volgorde ze komen. Met **Omgeving donkerder** wordt alles om de vorm donker, tot helemaal zwart.

![Het scherm Live, met een klok waarvan de omgeving donker is gemaakt](docs/live-nl.png)

### 3. Stuur het beeld door

- **Spout** (Windows) of **Syphon** (Mac): kies `MatchCut` als bron in je VJ-programma.
- **Eigen venster**: zet het op een tweede scherm en dubbelklik voor volledig scherm.
- **Video opnemen**: bewaart een mp4 op 60 beelden per seconde.

Bij **Formaat** staan 15 gangbare formaten, van oude beamers tot led-wanden en Reels. Je kunt ook zelf een formaat invullen, tot 7680 pixels.

## Zwarte versie

Klik rechtsboven op **Zwarte versie** en de hele app wordt zwart. De app onthoudt je keuze, en je taal ook.

![Het scherm Live in de zwarte versie](docs/black-nl.png)

## Toetsen

| Toets | Wat het doet |
| --- | --- |
| F11 | volledig scherm aan of uit (Escape sluit het ook) |
| 1 | naar Beelden |
| 2 | naar Live |
| Spatie | afspelen of pauze |
| Pijl links, pijl rechts | vorig of volgend beeld |

## Privacy

Je foto's worden op je eigen computer bekeken en gaan nergens heen. De app gaat alleen het internet op als je zelf een link van een website invult. Verkleinde versies, gevonden vormen en je instellingen worden bewaard in `.matchcutmaker` in je gebruikersmap, zodat een map de volgende keer meteen klaarstaat.

Gebruik je beelden van een website, let dan zelf op de rechten van de maker.

## Ontwikkelen

```
uv sync
uv run python tools/haal_model.py
uv run python start.py
uv run python -m pytest
```

| Bestand | Taak |
| --- | --- |
| `matchcut/segment.py` | hoofdvorm vinden (BiRefNet lite, anders grote vlakken) |
| `matchcut/kinds.py` | screenshots, tekst, memes, wazige en donkere foto's herkennen (CLIP) |
| `matchcut/raw.py` | Sony RAW-foto's lezen |
| `matchcut/shapes.py` | vormen vergelijken, groeperen, uitlijnen en op volgorde zetten |
| `matchcut/preview.py` | voorbeeld met de verwachte duur |
| `matchcut/library.py` | inlezen, analyseren en resultaten bewaren |
| `matchcut/engine.py` | live beeld in OpenGL, in een eigen proces |
| `matchcut/output.py` | Spout en Syphon |
| `matchcut/recorder.py` | video via FFmpeg |
| `matchcut/scrape.py` | beelden van een webpagina halen |
| `matchcut/app.py`, `matchcut/ui/` | venster, koppeling en UI (`taal.js` bevat de vertaling) |

Een tag zoals `v0.3` bouwt het installatiebestand en maakt een release, zie `.github/workflows/release.yml`. Zelf bouwen kan met `uv run pyinstaller bouw/matchcut.spec --noconfirm` en daarna Inno Setup met `bouw/installatie.iss`.

Gebruikte onderdelen en hun licenties staan in [THIRD-PARTY.md](THIRD-PARTY.md).
