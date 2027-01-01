#!/usr/bin/env python3
"""פרק ניסיון: סרטון פרשת השבוע (ביקש רם 1.1.2027). ציורים ב-Gemini וקריינות בעברית ב-Gemini TTS (Google AI Studio).
רץ מ-parasha-video.yml. לא מפרסם כלום: התוצרים נשמרים בענף parasha-video-drafts בלבד."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite
import base64, json, os, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path
D = Path(__file__).resolve().parent
OUT = D / "out"; OUT.mkdir(exist_ok=True)
KEY = os.environ["GEMINI_API_KEY"].strip()
S = json.loads((D / "script.json").read_text(encoding="utf-8"))
BASE = "https://generativelanguage.googleapis.com/v1beta/"
log = []

def req(path, body=None, timeout=240):
    r = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
    return json.load(polite.urlopen(r, timeout=timeout, idempotent=True))

def err(e, n=300):
    return (e.read().decode()[:n] if hasattr(e, "read") else str(e)[:300]).replace("\n", " ")

# ---------- ציורים ----------
def image_models():
    names = []
    try:
        for m in req("models?pageSize=1000").get("models", []):
            n, meth = m["name"].split("/", 1)[1], m.get("supportedGenerationMethods", [])
            if "image" in n and "generateContent" in meth: names.append(("gc", n))
            elif n.startswith("imagen") and "predict" in meth: names.append(("pr", n))
    except Exception as e:
        log.append(f"ERR listmodels {err(e)}")
    log.append("image models: " + ", ".join(n for _, n in names))
    names.sort(key=lambda x: (x[0] != "gc", "pro" in x[1]))  # קודם דגמי flash
    return names

def gen(kind, model, text, ref=None):
    if kind == "pr":
        r = req(f"models/{model}:predict", {"instances": [{"prompt": text}], "parameters": {"sampleCount": 1, "aspectRatio": "16:9"}})
        return base64.b64decode(r["predictions"][0]["bytesBase64Encoded"])
    parts = [{"text": text}]
    if ref:
        parts = [{"inlineData": {"mimeType": "image/png", "data": base64.b64encode(ref.read_bytes()).decode()}},
                 {"text": "Match the exact art style, palette and line work of the attached image. " + text}]
    r = req(f"models/{model}:generateContent", {"contents": [{"parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}}})
    return base64.b64decode(next(x["inlineData"]["data"] for x in r["candidates"][0]["content"]["parts"] if "inlineData" in x))

def images():
    models, chosen = image_models(), None
    for i, s in enumerate(S["scenes"]):
        out = OUT / s["img"]
        if out.exists(): continue
        ref = OUT / S["scenes"][0]["img"] if i and (OUT / S["scenes"][0]["img"]).exists() else None
        for kind, m in ([chosen] if chosen else models):
            try:
                out.write_bytes(gen(kind, m, S["style"] + s["prompt"], ref if kind == "gc" else None))
                log.append(f"OK {out.name} {m}"); chosen = (kind, m); break
            except Exception as e:
                log.append(f"ERR {out.name} {m} {err(e, 1800)}")
        if not out.exists() and not chosen:
            log.append("no image model works - stopping images"); return

# ---------- קריינות ----------
TTS_MODEL, VOICE = os.environ.get("TTS_MODEL", "gemini-3.8-flash-tts"), os.environ.get("VOICE", "Charon")
def tts(text):
    for a in range(4):
        try:
            r = req(f"models/{TTS_MODEL}:generateContent", {"contents": [{"parts": [{"text": text}]}],
                    "generationConfig": {"responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}, timeout=300)
            return base64.b64decode(r["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        except urllib.error.HTTPError as e:
            m = err(e); log.append(f"ERR tts {e.code} {m}")
            if e.code != 429 or "day" in m.lower(): raise
            time.sleep(40 * (a + 1))

def voice():
    halves = [S["scenes"][:4], S["scenes"][4:]]
    for n, h in enumerate(halves, 1):
        wav = OUT / f"voice{n}.wav"
        if wav.exists(): continue
        text = "\n\n".join(s["text"] for s in h)
        pcm = tts(text)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "-", str(wav)],
                       input=pcm, check=True)
        log.append(f"OK {wav.name} {TTS_MODEL} {VOICE}")

STEPS = os.environ.get("STEPS", "voice,images").split(",")
for step in [f for f in (voice, images) if f.__name__ in STEPS]:
    try: step()
    except Exception as e: log.append(f"ERR {step.__name__} {err(e)}")
(D / "log.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
print("\n".join(log))
