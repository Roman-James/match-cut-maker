# Components and licences

The installer contains work by others. After installing, the full licence texts are in the `_internal\licenties` folder of the program.

| Component | Used for | Licence |
| --- | --- | --- |
| [BiRefNet lite](https://github.com/ZhengPeng7/BiRefNet) ([ONNX version](https://huggingface.co/onnx-community/BiRefNet_lite-ONNX)) | finding the main shape | MIT |
| [CLIP ViT-B/32](https://github.com/openai/CLIP) ([ONNX version](https://huggingface.co/Xenova/clip-vit-base-patch32)) | recognising screenshots, text and memes | MIT |
| [FFmpeg](https://ffmpeg.org) | recording video | GPL 3 |
| [pi-heif](https://github.com/bigcat88/pillow_heif), with [libheif](https://github.com/strukturag/libheif) and [libde265](https://github.com/strukturag/libde265) | reading HEIC photos | BSD 3, LGPL 3 |
| [rawpy](https://github.com/letmaik/rawpy), with [LibRaw](https://www.libraw.org) | reading Sony RAW photos | MIT, LGPL 2.1 or CDDL 1.0 |
| [OpenCV](https://github.com/opencv/opencv-python) | image processing | Apache 2.0 |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | running the model | MIT |
| [Playwright](https://github.com/microsoft/playwright-python) | getting images from a website | Apache 2.0 |
| [pywebview](https://github.com/r0x0r/pywebview) | window | BSD 3 |
| [SpoutGL](https://github.com/jlai/Python-SpoutGL) | Spout | BSD 3 |
| [syphon-python](https://github.com/cansik/syphon-python) (Mac only) | Syphon | MIT |
| [ModernGL](https://github.com/moderngl/moderngl), [pyGLFW](https://github.com/FlorianRhiem/pyGLFW) | live view | MIT |
| [NumPy](https://numpy.org), [Pillow](https://python-pillow.github.io), [aiohttp](https://github.com/aio-libs/aiohttp), [Python](https://python.org) | foundation | BSD 3, MIT-CMU, Apache 2.0, PSF |

**FFmpeg** is a separate program that Match cut maker only calls. It is the unmodified build from [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg), made by [gyan.dev](https://www.gyan.dev/ffmpeg/builds/). The source code is on [ffmpeg.org](https://ffmpeg.org/download.html) and in the [gyan.dev releases](https://github.com/GyanD/codexffmpeg/releases).

**libheif, libde265 and LibRaw** are included unmodified as separate DLLs. You can replace them with your own version.

## Photos

The icon is made from these photos:

| Photo | Source | Status |
| --- | --- | --- |
| Orange slice | [rawpixel](https://www.rawpixel.com/image/5905088/photo-image-background-public-domain-fruit) | CC0 |
| Moon, by GeorgeTan#3 | [Flickr](https://www.flickr.com/photos/190270151@N02/51343294789) | Public Domain Mark |

The photos in the screenshots come from [Openverse](https://openverse.org) and were released by their makers into the public domain (CC0 or Public Domain Mark).
