# Gebruikte onderdelen en licenties

Het installatiebestand bevat onderdelen van anderen. De volledige licentieteksten staan na het installeren in de map `_internal\licenties` van het programma.

| Onderdeel | Waarvoor | Licentie |
| --- | --- | --- |
| [BiRefNet lite](https://github.com/ZhengPeng7/BiRefNet) ([ONNX-versie](https://huggingface.co/onnx-community/BiRefNet_lite-ONNX)) | hoofdvorm vinden | MIT |
| [FFmpeg](https://ffmpeg.org) | video opnemen | GPL 3 |
| [pi-heif](https://github.com/bigcat88/pillow_heif), met [libheif](https://github.com/strukturag/libheif) en [libde265](https://github.com/strukturag/libde265) | HEIC-foto's lezen | BSD 3, LGPL 3 |
| [OpenCV](https://github.com/opencv/opencv-python) | beeldbewerking | Apache 2.0 |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | model uitvoeren | MIT |
| [Playwright](https://github.com/microsoft/playwright-python) | beelden van een website halen | Apache 2.0 |
| [pywebview](https://github.com/r0x0r/pywebview) | venster | BSD 3 |
| [SpoutGL](https://github.com/jlai/Python-SpoutGL) | Spout | BSD 3 |
| [syphon-python](https://github.com/cansik/syphon-python) (alleen Mac) | Syphon | MIT |
| [ModernGL](https://github.com/moderngl/moderngl), [pyGLFW](https://github.com/FlorianRhiem/pyGLFW) | live beeld | MIT |
| [NumPy](https://numpy.org), [Pillow](https://python-pillow.github.io), [aiohttp](https://github.com/aio-libs/aiohttp), [Python](https://python.org) | basis | BSD 3, MIT-CMU, Apache 2.0, PSF |

**FFmpeg** is een los programma dat Match cut maker alleen aanroept. Het is de ongewijzigde build uit [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg), gemaakt door [gyan.dev](https://www.gyan.dev/ffmpeg/builds/). De broncode staat op [ffmpeg.org](https://ffmpeg.org/download.html) en in de [releases van gyan.dev](https://github.com/GyanD/codexffmpeg/releases).

**libheif en libde265** zitten er ongewijzigd in als losse DLL's. Je kunt ze vervangen door een eigen versie.

## Foto's in de schermafbeeldingen

De foto's op de GitHub-pagina komen uit [Openverse](https://openverse.org) en zijn door hun makers vrijgegeven als publiek domein (CC0 of Public Domain Mark).
