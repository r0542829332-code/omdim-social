#!/usr/bin/env python3
"""Narrate one section text file with Gemini TTS (Charon), verify each chunk by transcription,
retry chunks that deviate, and write a mastered MP3.  usage: tts_section.py sections/NN.txt"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[2])); import polite  # פניות מנומסות – ראו polite.py
import base64, difflib, json, os, re, subprocess, sys, tempfile, time, urllib.request, urllib.error

KEY = os.environ["GEMINI_KEY"]
TTS_MODEL, STT_MODEL, VOICE = "gemini-3.8-flash-tts", os.environ.get("STT_MODEL","gemini-3.5-transcribe"), "Charon"
class DailyQuota(Exception): pass
# 26.12.2026: ההוראה הארוכה באנגלית (עם הסימנים <<< >>>) הוקראה בעצמה בתחילת רוב הקטעים מאז 18.12.
# עכשיו הוראה קצרה בתבנית המומלצת ל-Gemini TTS ("Read aloud in a ... voice:"), בלי סימנים.
STYLE = "Read aloud in a warm, calm voice, like a professional audiobook narrator, at a relaxed pace:\n\n"
STYLE = os.environ.get("TTS_STYLE", STYLE)  # אפשרות להחליף את ההוראה (ערוץ זוג ידיים חדש, 27.12.2026); בלי המשתנה – בלי שינוי
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"

def call(model, body, timeout=300):
    for a in range(8):
        try:
            r = urllib.request.Request(URL.format(model), json.dumps(body).encode(),
                                       {"Content-Type": "application/json", "x-goog-api-key": KEY})
            return json.load(polite.urlopen(r, timeout=timeout))
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:1500]
            print(f"  HTTP {e.code} {msg}", file=sys.stderr)
            if e.code in (400, 401, 403): raise
            if e.code == 429 and "per day" in msg.lower() or (e.code == 429 and "PerDay" in msg):
                raise DailyQuota(model)
            time.sleep(min(30 * (a + 1), 180))
        except Exception as e:
            print(f"  ERR {e}", file=sys.stderr); time.sleep(20)
    raise RuntimeError("giving up")

def norm(t):
    t = re.sub(r"[֑-ׇ]", "", t)
    t = re.sub(r"[^א-ת ]", " ", t)
    return [re.sub(r"[וי]", "", w) for w in t.split() if w]   # ignore full/defective spelling

_CALLS = [0]
MAX_CALLS = int(os.environ.get("TTS_MAX_CALLS", "0") or 0)
def tts(text):
    _CALLS[0] += 1
    if MAX_CALLS and _CALLS[0] > MAX_CALLS:
        raise DailyQuota("share")  # חצי מהמכסה היומית לכל ספר (ביקש רם 4.12.2026)
    body = {"contents": [{"parts": [{"text": STYLE + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}
    d = call(TTS_MODEL, body)
    return base64.b64decode(d["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])

def transcribe(mp3):
    body = {"contents": [{"parts": [{"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(open(mp3, "rb").read()).decode()}},
            {"text": "תמלל את ההקלטה מילה במילה, בשפה שבה היא נאמרת: עברית באותיות עבריות, וכל מילה שנאמרת באנגלית - באותיות לועזיות, בלי לתרגם. בלי ניקוד, בלי הערות ובלי כותרות."}]}],
            "generationConfig": {"temperature": 0}}
    d = call(STT_MODEL, body)
    return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"])

def score(ch, heard):
    """דמיון בין הטקסט למה שהוקרא. norm מסנן אותיות לועזיות, ולכן קריאה בטעות של הוראות ההקראה באנגלית
    לא הורידה את הציון (פרק 18 של "זכות, לא בושה", 26.12.2026). עכשיו: מילים באנגלית שלא בטקסט,
    או פתיחה שלא מתחילה במילים של הטקסט - פסילה, וההקראה נעשית שוב."""
    ratio = difflib.SequenceMatcher(None, norm(ch), norm(heard)).ratio()
    allowed = {w.lower() for w in re.findall(r"[A-Za-z]+", ch)}
    extra = [w for w in re.findall(r"[A-Za-z]{2,}", heard) if w.lower() not in allowed]
    if len(extra) >= 2:
        print(f"  english not in text: {' '.join(extra[:12])}", file=sys.stderr)
        return min(ratio, 0.5)
    want, got = norm(ch)[:3], norm(heard)[:12]
    if want and not all(w in got for w in want):
        print(f"  opening mismatch: want {' '.join(want)} | heard {' '.join(got[:8])}", file=sys.stderr)
        return min(ratio, 0.6)
    return ratio

def chunks(text, size=2600):
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out, cur = [], ""
    for p in paras:
        if len(cur) + len(p) > size and cur:
            out.append(cur); cur = ""
        cur += p + "\n\n"
    if cur.strip(): out.append(cur)
    return out

src = sys.argv[1]
name = os.path.splitext(os.path.basename(src))[0]
out = f"audio/{name}.mp3"
if os.path.exists(out): sys.exit(0)
os.makedirs("audio", exist_ok=True); os.makedirs("work", exist_ok=True)
text = open(src, encoding="utf-8").read()
report = []
wavs = []
for i, ch in enumerate(chunks(text)):
    wav = f"work/{name}_{i:03d}.wav"
    part = f"parts/{name}_{i:03d}.mp3"
    if os.path.exists(part):
        wavs.append(part); continue
    if not os.path.exists(wav):
        best = None
        for attempt in range(3):  # ניסיון שלישי כשקטע נפסל (למשל קריאת ההוראות באנגלית)
            pcm = tts(ch)
            tmpw = wav + f".try{attempt}.wav"; tmpm = tmpw + ".mp3"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1",
                            "-i", "-", tmpw], input=pcm, check=True)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmpw, "-b:a", "64k", tmpm], check=True)
            try:
                ratio = score(ch, transcribe(tmpm))
            except DailyQuota:
                print("  stt quota over - keeping unverified", file=sys.stderr); ratio = -1.0
            except Exception as e:
                print("  stt failed", e, file=sys.stderr); ratio = 0.0
            print(f"{name} chunk {i} try {attempt} ratio {ratio:.3f}", file=sys.stderr)
            if best is None or ratio > best[0]: best = (ratio, tmpw)
            if ratio >= 0.88 or ratio == -1.0: break
        os.replace(best[1], wav)
        if best[0] == -1.0: report.append(f"{name} chunk {i}: not verified")
        elif best[0] < 0.88: report.append(f"{name} chunk {i}: best ratio {best[0]:.3f}")
    os.makedirs("parts", exist_ok=True)
    cov = ["-i", "cover.jpg", "-map", "0:a", "-map", "1:v", "-c:v", "copy", "-disposition:v", "attached_pic",
           "-id3v2_version", "3", "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)",
           "-metadata", "album=" + os.environ.get("ALBUM", "עומדים על הרגליים"), "-metadata", "artist=רם שמריהו מנשה"] if os.path.exists("cover.jpg") else []
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav] + cov + ["-ac", "1", "-b:a", "64k", part], check=True)
    with open("upload_list.txt", "a") as f: f.write(part + "\n")
    wavs.append(part)

lst = f"work/{name}_list.txt"
pad = "work/pause.mp3"
if not os.path.exists(pad):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.8", "-b:a", "64k", pad], check=True)
open(lst, "w").write("".join(f"file '{os.path.abspath(w)}'\nfile '{os.path.abspath(pad)}'\n" for w in wavs))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                "-map", "0:a", "-af", "loudnorm=I=-19:TP=-3:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", out], check=True)
with open("issues.log", "a") as f:
    for r in report: f.write(r + "\n")
print("DONE", out)
