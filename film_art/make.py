#!/usr/bin/env python3
"""ציורים לפיילוט המצויר של "החותם האנושי" פרק 1, עם Gemini (ביקש רם 28.12.2026). רץ מ-film-art.yml."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite
import base64, json, os, sys, urllib.request
from pathlib import Path
D = Path(__file__).resolve().parent
OUT = D / "out"; OUT.mkdir(exist_ok=True)
KEY = os.environ["GEMINI_API_KEY"].strip()
P = json.loads((D / "prompts.json").read_text(encoding="utf-8"))
MODELS = [m for m in [os.environ.get("IMG_MODEL"), "gemini-2.5-flash-image", "gemini-2.0-flash-preview-image-generation"] if m]
log = []

def gen(text, out, ref=None, aspect="16:9"):
    parts = [{"text": text}]
    if ref:
        parts.insert(0, {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(ref.read_bytes()).decode()}})
        parts[1]["text"] = "Use the attached character sheet as the exact look of Hanoch (face, beard, glasses, shirt). " + text
    body = json.dumps({"contents": [{"parts": parts}],
                       "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspect}}}).encode()
    for model in MODELS:
        try:
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                         data=body, headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
            r = json.load(polite.urlopen(req, timeout=180, idempotent=True))
            data = next(x["inlineData"]["data"] for x in r["candidates"][0]["content"]["parts"] if "inlineData" in x)
            out.write_bytes(base64.b64decode(data)); log.append(f"OK {out.name} {model}"); return True
        except Exception as e:
            msg = e.read().decode()[:300] if hasattr(e, "read") else str(e)[:300]
            log.append(f"ERR {out.name} {model} {msg}")
    return False

ref = OUT / P["ref"]["img"]
if not ref.exists():
    gen(P["style"] + P["ref"]["prompt"].replace("CHAR", P["hanoch"]), ref, aspect="16:9")
for s in P["scenes"]:
    out = OUT / s["img"]
    if out.exists() and "--force" not in sys.argv:
        continue
    gen(P["style"] + s["prompt"].replace("CHAR", P["hanoch"]), out, ref if (s["ref"] and ref.exists()) else None)
(D / "log.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
print("\n".join(log))
