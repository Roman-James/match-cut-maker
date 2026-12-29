"""Live beeld delen met andere programma's: Spout op Windows, Syphon op de Mac."""
from __future__ import annotations

import sys

GL_TEXTURE_2D = 0x0DE1
NAME = "MatchCut"


class SpoutShare:
    label = "Spout"

    def __init__(self):
        import SpoutGL
        self.sender = SpoutGL.SpoutSender()
        self.sender.setSenderName(NAME)

    def send(self, texture: int, w: int, h: int) -> bool:
        return self.sender.sendTexture(texture, GL_TEXTURE_2D, w, h, True, 0)

    def close(self):
        self.sender.releaseSender()


class SyphonShare:
    label = "Syphon"

    def __init__(self):
        import syphon
        self.server = syphon.SyphonOpenGLServer(NAME)   # gebruikt de actieve OpenGL-context

    def send(self, texture: int, w: int, h: int) -> bool:
        self.server.publish_frame_texture(texture, size=(w, h))
        return True

    def close(self):
        self.server.stop()


def open_share():
    if sys.platform == "win32":
        return SpoutShare()
    if sys.platform == "darwin":
        return SyphonShare()
    raise RuntimeError("Beeld delen werkt alleen op Windows en Mac.")
