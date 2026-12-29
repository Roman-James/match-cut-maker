"""Video opnemen: beelden gaan als NV12 naar FFmpeg, dat ze op de videokaart comprimeert."""
from __future__ import annotations

import queue
import shutil
import subprocess
import sys
import threading

NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def ffmpeg_path() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def pick_encoder(ffmpeg: str, big=False) -> list[str]:
    """Eerste coder die het echt doet, met de processor als laatste redmiddel.

    `big` is voor beelden met een kant boven 4096: dat kan een videokaart alleen als HEVC.
    """
    gpu = {"win32": [["h264_nvenc", "-preset", "p5", "-cq", "19", "-b:v", "0"], ["h264_amf", "-quality", "quality", "-b:v", "30M"], ["h264_qsv", "-global_quality", "20"]],
           "darwin": [["h264_videotoolbox", "-b:v", "40M"]]}.get(sys.platform, [])
    if big:
        gpu = [[c[0].replace("h264", "hevc"), *c[1:], "-tag:v", "hvc1"] for c in gpu]
    for c in gpu:
        test = [ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=s=640x480:d=0.1", "-pix_fmt", "nv12", "-c:v", *c, "-f", "null", "-"]
        try:
            if subprocess.run(test, capture_output=True, creationflags=NO_WINDOW, timeout=20).returncode == 0:
                return c
        except (OSError, subprocess.TimeoutExpired):
            pass
    return ["libx264", "-preset", "veryfast", "-crf", "18"]


class Recorder:
    def __init__(self, path: str, w: int, h: int, fps: int, ffmpeg: str, encoder: list[str]):
        self.path, self.frames, self.lost, self.error = path, 0, 0, None
        self.queue: queue.Queue = queue.Queue(maxsize=24)
        cmd = [ffmpeg, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "nv12", "-s", f"{w}x{h}", "-r", str(fps),
               "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-i", "-",
               "-c:v", *encoder, "-g", str(fps), "-pix_fmt", "yuv420p" if encoder[0] == "libx264" else "nv12",
               "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-movflags", "+faststart", path]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
        self.thread = threading.Thread(target=self._write, daemon=True)
        self.thread.start()

    def _write(self):
        while (item := self.queue.get()) is not None:
            data, times = item
            if self.error:
                continue
            try:
                for _ in range(times):
                    self.proc.stdin.write(data)
                    self.frames += 1
            except OSError:
                self.error = "FFmpeg stopte onverwacht."

    def add(self, data: bytes, times: int):
        """`times` > 1 herhaalt een beeld als de weergave er een oversloeg; zo blijft de duur kloppen."""
        times += self.lost
        try:
            self.queue.put_nowait((data, times))
            self.lost = 0
        except queue.Full:
            self.lost = times

    def close(self) -> str | None:
        """Rondt het bestand af. Geeft een foutmelding, of None als alles goed ging."""
        self.queue.put(None)
        self.thread.join()
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        err = self.proc.stderr.read().decode("utf-8", "replace").strip()
        code = self.proc.wait()
        return self.error or (err or f"FFmpeg gaf fout {code}") if code or self.error else None
