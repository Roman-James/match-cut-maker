"""Haalt de modellen op en controleert ze: BiRefNet lite voor de vormen en CLIP voor de filters (allebei MIT-licentie)."""
import hashlib
import pathlib
import urllib.request

HUB = "https://huggingface.co/"
MODELS = {
    "birefnet_lite_fp16.onnx": (115, HUB + "onnx-community/BiRefNet_lite-ONNX/resolve/de15b22ba131738a16dff04aab8bdf8dc32e3ac1/onnx/model_fp16.onnx",
                                "d39b897ceb16ae654c1731f3dba0cf9b368d9cae74b5a57459b455cc8bfec402"),
    "clip_vision_int8.onnx": (89, HUB + "Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/onnx/vision_model_quantized.onnx",
                              "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"),
}
folder = pathlib.Path(__file__).resolve().parents[1] / "models"
folder.mkdir(exist_ok=True)
for name, (size, url, sha) in MODELS.items():
    path = folder / name
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == sha:
        continue
    print(f"Model ophalen ({size} MB)...")
    data = urllib.request.urlopen(url).read()
    if hashlib.sha256(data).hexdigest() != sha:
        raise SystemExit("Het opgehaalde model klopt niet. Probeer het opnieuw.")
    path.write_bytes(data)
print("De modellen staan klaar.")
