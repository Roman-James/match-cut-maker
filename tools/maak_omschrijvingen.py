"""Rekent de omschrijvingen voor de filters uit met het tekstdeel van CLIP (MIT-licentie).

Alleen nodig als de omschrijvingen veranderen:
uv run --no-project --with "tokenizers<1",onnxruntime,numpy python tools/maak_omschrijvingen.py <map met clip_text.onnx en tokenizer.json>
"""
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

TEXT = {
    "screenshot": ["a screenshot of a computer desktop", "a screenshot of a software window with menus and buttons", "a screenshot of a website", "a screenshot of a phone app",
                   "a screenshot of a chat conversation", "a screenshot of a video game with a user interface", "a screenshot of a text editor with code", "a screenshot of a map application"],
    "tekst": ["a scanned document", "a page of text", "a photo of a receipt", "a photo of a paper form", "a handwritten note", "a presentation slide with text", "an infographic with charts and text",
              "a newspaper article", "a spreadsheet or table of numbers", "a scanned typewritten letter"],
    "meme": ["an internet meme with a caption", "an image macro with bold white text at the top and bottom", "a funny meme with text", "a demotivational poster with a black border and a caption", "a picture with a joke written on it"],
    "": ["a photo", "a photo of an object", "a photo of a person", "a photo of people in the street", "a photo of an animal", "a landscape photo", "a photo of a building", "a photo of food", "a macro photo", "a photo of the moon",
         "a night photo of city lights", "a black and white photo", "a painting", "a drawing", "an illustration", "a photo of a clock", "a photo of a coin", "a photo of a shop sign", "a photo of a neon sign", "a photo of a road sign",
         "graffiti on a wall", "a book cover", "an album cover", "a movie poster", "a product photo on a white background", "a photo of a vinyl record", "a photo of a laptop on a desk", "a photo of a person holding a phone",
         "a 3d render", "an abstract pattern", "a photo of a tattoo", "a photo of an open book on a table", "a photo of a flower", "a photo of a car", "a logo"],
}

if __name__ == "__main__":
    src = Path(sys.argv[1])
    tok = Tokenizer.from_file(str(src / "tokenizer.json"))
    ses = ort.InferenceSession(str(src / "clip_text.onnx"), providers=["CPUExecutionProvider"])
    e = np.array([ses.run(None, {"input_ids": np.array([tok.encode(t).ids], np.int64)})[0][0] for l in TEXT.values() for t in l], np.float32)
    np.savez(Path(__file__).resolve().parents[1] / "matchcut" / "omschrijvingen.npz", words=e / np.linalg.norm(e, axis=1, keepdims=True), kind=np.array([k for k, l in TEXT.items() for _ in l]))
