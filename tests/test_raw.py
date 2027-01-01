import numpy as np
import pytest

from matchcut import images, raw


def test_sony_raw_is_picked_up():
    assert {".arw", ".sr2", ".srf"} <= images.EXTENSIONS


def test_broken_file_gives_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(raw, "CACHE", tmp_path / "cache")
    f = tmp_path / "kapot.ARW"
    f.write_bytes(b"II*\0" + b"niets" * 50)
    with pytest.raises(Exception):
        images.read_rgb(f)


def test_colours_follow_the_camera():
    rng = np.random.default_rng(1)
    dark = rng.integers(2000, 20000, (200, 300, 3), np.uint16)
    camera = (dark[::2, ::2] / 20000 * 255).astype(np.uint8)
    got = raw._same_look(dark, camera)
    assert got.dtype == np.uint8 and abs(got.mean() - camera.mean()) < 6
