import cv2
import numpy as np

from matchcut import kinds

PHOTO = {"screenshot": 0.1, "tekst": 0.1, "meme": 0.05, "wazig": 60, "donker": 200}


def test_reason_follows_the_switches():
    shot = PHOTO | {"screenshot": 0.8}
    assert kinds.reason(PHOTO, dict.fromkeys(kinds.FILTERS, True)) is None
    assert kinds.reason(shot, kinds.FILTERS) == "screenshot"
    assert kinds.reason(shot, kinds.FILTERS | {"screenshot": False}) is None
    assert kinds.reason({}, kinds.FILTERS) is None


def test_blur_and_dark_without_model():
    rng = np.random.default_rng(1)
    sharp = cv2.resize(rng.integers(0, 255, (60, 80, 3), np.uint8), (800, 600), interpolation=cv2.INTER_NEAREST)
    judge = kinds.Judge(None)
    assert not kinds.matches(judge(sharp, "foto.jpg"), "wazig")
    assert kinds.matches(judge(cv2.GaussianBlur(sharp, (0, 0), 25), "foto.jpg"), "wazig")
    assert kinds.matches(judge(sharp // 20, "foto.jpg"), "donker")
    assert kinds.matches(judge(sharp, "Screenshot 2026-12-29.png"), "screenshot")


def test_moon_in_a_black_sky_is_not_dark():
    sky = np.zeros((600, 800, 3), np.uint8)
    cv2.circle(sky, (400, 300), 90, (200, 200, 200), -1)
    assert kinds.light(sky) > kinds.DARK
