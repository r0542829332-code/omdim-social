#!/usr/bin/env python3
"""יוצר את תמונות פוסטי חנוכה לאינסטגרם עם Gemini (ביקש רם 3.12.2026). רץ מ-images.yml."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite  # פניות מנומסות – ראו polite.py
import base64, json, os, sys, urllib.request
from pathlib import Path
D = Path(__file__).resolve().parent
KEY = os.environ["GEMINI_API_KEY"].strip()
STYLE = ("Professional square-ish product photo for Instagram, warm soft cozy evening light, shallow depth of field, "
         "photorealistic, high quality. Absolutely no text, no letters, no logos and no brand names anywhere in the image. Scene: ")
errors = []
for p in json.loads((D / "posts.json").read_text(encoding="utf-8")):
    out = D / p["img"]
    if out.exists() and "--force" not in sys.argv:
        continue
    body = json.dumps({"contents": [{"parts": [{"text": STYLE + p["prompt"]}]}],
                       "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "4:5"}}}).encode()
    for model in [os.environ.get("IMG_MODEL", "gemini-2.5-flash-image"), "gemini-2.0-flash-preview-image-generation"]:
        try:
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                         data=body, headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
            r = json.load(polite.urlopen(req, timeout=120))
            parts = r["candidates"][0]["content"]["parts"]
            data = next(x["inlineData"]["data"] for x in parts if "inlineData" in x)
            out.write_bytes(base64.b64decode(data))
            print("נוצרה", p["img"], "עם", model)
            break
        except Exception as e:
            msg = e.read().decode()[:300] if hasattr(e, "read") else str(e)[:300]
            print("שגיאה", p["img"], model, msg)
    else:
        errors.append(p["img"])
if errors:
    sys.exit("לא נוצרו: " + ", ".join(errors))
