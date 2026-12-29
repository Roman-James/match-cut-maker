"""Haalt het segmentatiemodel (BiRefNet lite, MIT-licentie) op en controleert het bestand."""
import hashlib, pathlib, urllib.request
URL = "https://huggingface.co/onnx-community/BiRefNet_lite-ONNX/resolve/de15b22ba131738a16dff04aab8bdf8dc32e3ac1/onnx/model_fp16.onnx"
SHA = "d39b897ceb16ae654c1731f3dba0cf9b368d9cae74b5a57459b455cc8bfec402"
path = pathlib.Path(__file__).resolve().parents[1] / "models" / "birefnet_lite_fp16.onnx"
if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
    print("Model ophalen (115 MB)...")
    data = urllib.request.urlopen(URL).read()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise SystemExit("Het opgehaalde model klopt niet. Probeer het opnieuw.")
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(data)
print("Model staat klaar.")
