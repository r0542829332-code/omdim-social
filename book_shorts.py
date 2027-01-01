#!/usr/bin/env python3
"""שורט יומי ליוטיוב מפוסט הספר של היום (ביקש רם 1.1.2027: "2. בצע").

ביום שיש בו פוסט ספר שנקבע לתאריך (תוכנית ינואר, content_queue.json עם pin), נוצר Short אנכי:
כריכת הספר על רקע מטושטש, הכותרת, וקריינות קצרה בעברית ב-Gemini TTS (Google AI Studio).
- רק יוטיוב. פייסבוק, אינסטגרם ו-Threads עוברים דרך Muse בלבד (כלל של רם).
- בשבת לא מעלים. שורט אחד לכל פוסט (stats/book_shorts.json). אין ניסיון חוזר אחרי העלאה שאולי הצליחה.
- ביוטיוב מסומן containsSyntheticMedia, ובסרטון ובתיאור כתוב שהקריינות נוצרה בבינה מלאכותית.
- בלי הבטחות רפואיות: הקריינות נבנית רק מהטקסט שכבר אושר לפוסט, בלי מחירים ובלי קישורים.

  python book_shorts.py dry [id]   – יוצר את הסרטון ב-out_shorts/ בלי להעלות
  python book_shorts.py publish    – יוצר ומעלה את השורט של היום
"""
import base64, datetime, json, os, re, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import polite, plan, post

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out_shorts"
DONE = ROOT / "stats" / "book_shorts.json"
FONT = str(ROOT / "Heebo.ttf")
PODCAST = "https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob"
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
TTS_MODEL, VOICE = os.environ.get("TTS_MODEL", "gemini-3.8-flash-tts"), os.environ.get("VOICE", "Charon")
W, H = 1080, 1920


def queue():
    q = json.loads((ROOT / "content_queue.json").read_text(encoding="utf-8"))
    return [dict(p, _i=i) for i, p in enumerate(q)]


def key(p):
    return p.get("id") or f"{p.get('from')}|{p.get('headline')}"


def today_post():
    t = plan.today()
    for p in queue():
        if p.get("pin") and p.get("type") == "book" and p.get("from", "0000") <= t <= p.get("until", "9999"):
            return p


def narration(p):
    lines = [p.get("headline", "")]
    for ln in p["text"].splitlines():
        ln = ln.strip()
        if not ln or "₪" in ln or "http" in ln:
            continue
        lines.append(ln)
    out = ""
    for s in re.split(r"(?<=[.!?:])\s+", " ".join(lines)):
        if len(out) + len(s) > 430:
            break
        out = (out + " " + s).strip()
    return out + " הקישור לספר נמצא בתיאור."


def tts(text):
    body = {"contents": [{"parts": [{"text": "קרא בעברית, בקול חם וברור ובקצב נעים:\n" + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}
    for a in range(3):
        r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{TTS_MODEL}:generateContent",
                                   data=json.dumps(body).encode(),
                                   headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
        try:
            j = json.load(polite.urlopen(r, timeout=300, idempotent=True))
            return base64.b64decode(j["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        except urllib.error.HTTPError as e:
            m = e.read().decode()[:300]
            if e.code != 429 or "day" in m.lower():
                raise RuntimeError(f"TTS {e.code}: {m}")
            time.sleep(40 * (a + 1))
    raise RuntimeError("TTS: עומס, לא הצליח")


def frame(p, png):
    cover_path = ROOT / (p.get("cover") or "docs/brand/cover.png")
    if not cover_path.exists():
        cover_path = ROOT / "docs/brand/cover.png"
    cover = Image.open(cover_path).convert("RGB")
    bg = cover.resize((W, int(W * cover.height / cover.width))).resize((W, H)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (15, 20, 30)), 0.45)
    cw = 760
    c = cover.resize((cw, int(cw * cover.height / cover.width)))
    if c.height > 1000:
        c = cover.resize((int(1000 * cover.width / cover.height), 1000))
    bg.paste(c, ((W - c.width) // 2, 560))
    d = ImageDraw.Draw(bg)
    f1, f2, f3 = ImageFont.truetype(FONT, 72, layout_engine=ImageFont.Layout.BASIC), ImageFont.truetype(FONT, 44, layout_engine=ImageFont.Layout.BASIC), ImageFont.truetype(FONT, 34, layout_engine=ImageFont.Layout.BASIC)
    y = 150
    for ln in post.wrap_rtl(d, p.get("headline", ""), f1, W - 140)[:4]:
        v = get_display(ln)
        d.text(((W - d.textlength(v, font=f1)) / 2, y), v, font=f1, fill="white", stroke_width=3, stroke_fill="black")
        y += 92
    y = 560 + c.height + 50
    for t, f, col in (("הספר בבוקפוד · הקישור בתיאור", f2, (255, 220, 120)),
                      ("רם שמריהו מנשה", f2, "white"),
                      ("הקריינות נוצרה בבינה מלאכותית", f3, (210, 210, 210))):
        v = get_display(t)
        d.text(((W - d.textlength(v, font=f)) / 2, y), v, font=f, fill=col, stroke_width=2, stroke_fill="black")
        y += 66
    bg.save(png)


def make(p):
    OUT.mkdir(exist_ok=True)
    png, wav, mp4 = OUT / "frame.png", OUT / "voice.wav", OUT / "short.mp4"
    frame(p, png)
    text = narration(p)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "-", str(wav)],
                   input=tts(text), check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(png), "-i", str(wav),
                    "-af", "apad=pad_dur=1.5", "-c:v", "libx264", "-tune", "stillimage", "-r", "30", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", "-t", "58", str(mp4)], check=True)
    (OUT / "narration.txt").write_text(text, encoding="utf-8")
    return mp4, text


def description(p):
    link = p.get("link", "")
    return (f"{p['text'].strip()}\n\n📖 הספר בבוקפוד: {link}\n🎧 הפודקאסט בספוטיפיי: {PODCAST}\n\n"
            f"{p.get('disclaimer', '')}\nהקריינות בסרטון נוצרה בבינה מלאכותית.\n\n#Shorts #ספרים #בוקפוד").strip()


def upload(mp4, p):
    tok = post.yt_access_token()
    title = (p.get("headline", "ספר חדש") + " #Shorts")[:100]
    meta = {"snippet": {"title": title, "description": (description(p) + post.YT_FOOTER)[:4900], "categoryId": "27",
                        "defaultLanguage": "he", "tags": ["ספרים", "בוקפוד", "ספר חדש", "רם שמריהו מנשה"]},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    data = mp4.read_bytes()
    r = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                               data=json.dumps(meta).encode(), method="POST",
                               headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                                        "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))})
    with polite.urlopen(r, timeout=60) as resp:
        loc = resp.headers["Location"]
    up = urllib.request.Request(loc, data=data, method="PUT", headers={"Content-Type": "video/mp4"})
    with polite.urlopen(up, timeout=600) as resp:
        return json.loads(resp.read()).get("id")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    if mode == "dry" and len(sys.argv) > 2:
        p = queue()[int(sys.argv[2])]
    else:
        p = today_post()
    if not p:
        print("אין היום פוסט ספר שנקבע לתאריך – אין שורט.")
        return
    done = json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else {}
    if mode == "publish":
        if plan.now().weekday() == 5:
            print("שבת – לא מעלים."); return
        if key(p) in done:
            print("השורט לפוסט הזה כבר עלה:", done[key(p)]); return
    mp4, text = make(p)
    print("קריינות:", text)
    if mode != "publish":
        print("נוצר בלי העלאה:", mp4); return
    done[key(p)] = {"date": plan.today(), "status": "uploading"}
    DONE.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        vid = upload(mp4, p)
        done[key(p)] = {"date": plan.today(), "youtube": vid}
        print("עלה ליוטיוב:", f"https://youtu.be/{vid}")
    except Exception as e:  # לא מנסים שוב: ייתכן שההעלאה הצליחה
        done[key(p)] = {"date": plan.today(), "error": str(e)[:300]}
        print("שגיאה בהעלאה:", e)
    DONE.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
