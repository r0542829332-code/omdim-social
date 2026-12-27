#!/usr/bin/env python3
"""בדיקה שתחילת הקריינות בעברית (נוספה 27.12.2026 אחרי שהגרסה הראשונה של סרטון 1 נפתחה באנגלית).
גוזר את 25 השניות הראשונות, מבקש מ-Gemini לזהות את השפה ולתמלל בלי לתרגם, ונכשל אם זו לא עברית."""
import base64, json, os, subprocess, sys, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import polite
mp3 = sys.argv[1]
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp3, "-t", "25", "/tmp/head.mp3"], check=True)
body = {"contents": [{"parts": [{"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(open("/tmp/head.mp3", "rb").read()).decode()}},
        {"text": "In which language is this recording spoken? First line: only the language name in English (for example Hebrew or English). Then transcribe exactly what is said, in the language it is said, without translating."}]}],
        "generationConfig": {"temperature": 0}}
r = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/" + os.environ.get("STT_MODEL", "gemini-3.5-transcribe") + ":generateContent",
        json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_KEY"]})
d = json.load(polite.urlopen(r, timeout=180))
txt = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])
print(txt)
first = txt.strip().splitlines()[0].lower() if txt.strip() else ""
if "hebrew" not in first or "english" in first:
    sys.exit("תחילת הקריינות לא בעברית – לא שומרים")
