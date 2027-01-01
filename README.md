<h1><img src="docs/logo.png" width="56" alt=""> Match cut maker</h1>

**English** | [Nederlands](README.nl.md)

Turns a folder of loose photos into a live match cut. Every cut jumps to another image, while the main shape stays in the same place at the same size.

<p align="center"><img src="docs/demo.gif" width="560" alt="A moon, a clock, a basketball and a cup of coffee alternate in exactly the same place. Then everything around the shape turns black."></p>

<p align="center">
<a href="https://github.com/Roman-James/match-cut-maker/releases/latest/download/Match-cut-maker-Windows.exe"><img src="docs/button-windows.svg" height="64" alt="Download for Windows"></a>&nbsp;&nbsp;
<a href="#mac"><img src="docs/button-mac.svg" height="64" alt="Mac: run it yourself"></a>
</p>

## Install

### Windows

1. Click **Download for Windows** and open the file.
2. Windows may say that it protected your PC, because the file is not digitally signed. Click **More info** and then **Run anyway**.
3. Follow the steps and start **Match cut maker** from the Start menu.

You need Windows 10 or 11 (64-bit). A dedicated graphics card makes analysing photos much faster. All versions, with checksums, are under [releases](https://github.com/Roman-James/match-cut-maker/releases).

### Mac

The Mac version has **not been tested on a Mac yet**, so there is no ready-made app. You can try it yourself:

1. Install [uv](https://docs.astral.sh/uv/). To get images from websites you also need Chrome or Edge.
2. [Download the source code](https://github.com/Roman-James/match-cut-maker/archive/refs/heads/main.zip) and unzip it.
3. Open Terminal, type `cd ` followed by a space, drag the unzipped folder into the window and press Enter.
4. Run `bash "Start op Mac.command"`. The first time, this also downloads the models (205 MB).

Does it work, or not? Let me know under [Issues](https://github.com/Roman-James/match-cut-maker/issues).

## How it works

### 1. Choose your images

Drag a folder into the window or paste a link to a website. You first see a preview with a few images, how many there are and how long it will take on your computer. You can also choose to use fewer images.

Sony RAW photos (.ARW) work too, just like normal photos.

![The preview window, with sample photos, the number of images and the expected time](docs/preview-en.png)

The app finds the main shape in every image and puts images with the same shape together. You decide which shapes go in. **How alike must shapes be** sets how strict the app is. Images that match poorly are at the bottom and are off by default.

**Filters** leave out screenshots, documents and text, memes, blurry photos and very dark photos. You turn each one on or off. What is left out stays visible with the reason, one click brings it back, and nothing is deleted from your computer. The filters are not perfect, so have a quick look at what they leave out.

![The Images screen, with photos sorted by shape and a percentage for each photo](docs/images-en.png)

### 2. Play the match cut live

Set the speed, how exactly the shapes line up and the order they come in. **Darken surroundings** darkens everything around the shape, all the way to black.

![The Live screen, with the surroundings of a clock darkened](docs/live-en.png)

### 3. Send it on

- **Spout** (Windows) or **Syphon** (Mac): choose `MatchCut` as a source in your VJ program.
- **Separate window**: put it on a second screen and double-click for full screen.
- **Record video**: saves an mp4 at 60 frames per second.

**Size** has 15 common sizes, from old projectors to LED walls and Reels, or enter your own up to 7680 pixels.

## Black version

Click **Black version** at the top right and the whole app goes black. The app remembers your choice, and your language too.

![The Live screen in the black version](docs/black-en.png)

## Keys

| Key | What it does |
| --- | --- |
| F11 | full screen on or off (Escape also closes it) |
| 1 | go to Images |
| 2 | go to Live |
| Space | play or pause |
| Left, right arrow | previous or next image |

## Privacy

Your photos are analysed on your own computer and are not sent anywhere. The app only goes online when you enter a website link yourself. Small versions, detected shapes and your settings are kept in `.matchcutmaker` in your user folder, so a folder is ready right away next time.

If you use images from a website, check the maker's rights yourself.

## Development

```
uv sync
uv run python tools/haal_model.py
uv run python start.py
uv run python -m pytest
```

The code comments are in Dutch.

| File | Task |
| --- | --- |
| `matchcut/segment.py` | find the main shape (BiRefNet lite, otherwise large areas) |
| `matchcut/kinds.py` | recognise screenshots, text, memes, blurry and dark photos (CLIP) |
| `matchcut/raw.py` | read Sony RAW photos |
| `matchcut/shapes.py` | compare, group, align and order shapes |
| `matchcut/preview.py` | preview with the expected time |
| `matchcut/library.py` | read and analyse images and keep the results |
| `matchcut/engine.py` | live view in OpenGL, in its own process |
| `matchcut/output.py` | Spout and Syphon |
| `matchcut/recorder.py` | video through FFmpeg |
| `matchcut/scrape.py` | get images from a web page |
| `matchcut/app.py`, `matchcut/ui/` | window, connection and UI (`taal.js` holds the translation) |

A tag such as `v0.3` builds the installer and makes a release, see `.github/workflows/release.yml`. To build it yourself, run `uv run pyinstaller bouw/matchcut.spec --noconfirm` and then Inno Setup with `bouw/installatie.iss`.

Components used and their licences are in [THIRD-PARTY.md](THIRD-PARTY.md).
