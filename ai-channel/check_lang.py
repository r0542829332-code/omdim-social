#!/usr/bin/env python3
"""בדיקה שתחילת הקריינות בעברית (נוספה 27.12.2026 אחרי שהגרסה הראשונה של סרטון 1 נפתחה באנגלית).
גוזר את 25 השניות הראשונות ומבקש מ-Gemini לתמלל בלי לתרגם. מחליט לפי כמות האותיות העבריות מול הלועזיות.
29.12.2026: תשובה ריקה גרמה לכישלון ולאיבוד הקובץ – עכשיו מדפיסים את התשובה, מנסים פעם נוספת, ויוצאים בקוד 2 כשלא ידוע."""
import base64, json, os, re, subprocess, sys, time, urllib.request, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import polite
mp3 = sys.argv[1]
start = sys.argv[2] if len(sys.argv) > 2 else "0"  # 30.12.2026: אפשר לבדוק גם קטעים מאמצע הקובץ
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", start, "-i", mp3, "-t", "25", "/tmp/head.mp3"], check=True)
audio = base64.b64encode(open("/tmp/head.mp3", "rb").read()).decode()
PROMPTS = ["Transcribe this recording word for word, in the language it is actually spoken. Do not translate. If it is Hebrew write Hebrew letters, if it is English write English letters.",
           "תמלל את ההקלטה מילה במילה, בשפה שבה היא נאמרת: עברית באותיות עבריות, וכל מילה שנאמרת באנגלית - באותיות לועזיות, בלי לתרגם."]
txt = ""
for p in PROMPTS:
    body = {"contents": [{"parts": [{"inlineData": {"mimeType": "audio/mp3", "data": audio}}, {"text": p}]}], "generationConfig": {"temperature": 0}}
    r = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/" + os.environ.get("STT_MODEL", "gemini-3.5-transcribe") + ":generateContent",
            json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_KEY"]})
    try:
        d = json.load(polite.urlopen(r, timeout=180))
    except Exception as e:
        print("שגיאה:", e); time.sleep(20); continue
    txt = "".join(x.get("text", "") for c in d.get("candidates", []) for x in c.get("content", {}).get("parts", []))
    if txt.strip():
        break
    print("תשובה ריקה:", json.dumps(d, ensure_ascii=False)[:800]); time.sleep(10)
print(f"תמלול 25 שניות מ-{start}:\n" + txt)
he, en = len(re.findall(r"[א-ת]", txt)), len(re.findall(r"[A-Za-z]", txt))
print(f"אותיות עבריות {he}, לועזיות {en}")
if not txt.strip():
    sys.exit(2)
if en > he * 0.2:
    sys.exit(1)
