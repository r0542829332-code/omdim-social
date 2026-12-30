#!/usr/bin/env python3
"""
פרסום אוטומטי של פרקי "עומדים על הרגליים" מספוטיפיי לפייסבוק ולאינסטגרם.

רץ ב-GitHub Actions (ללא דפדפן). בכל ריצה:
  1. קורא את פיד ה-RSS של התוכנית (Spotify for Creators).
  2. בוחר את הפרקים הוותיקים ביותר שעוד לא פורסמו (MAX_PER_RUN בכל ריצה).
  3. יוצר סרטון 9:16 (כריכה + גל קול + כותרת בעברית + קטע שמע מהפרק).
  4. כותב כיתוב בעברית בעזרת Gemini (ואם אין - תבנית קבועה).
  5. מפרסם לעמוד הפייסבוק ול-Instagram Reels דרך ה-API הרשמי של Meta.
  6. שומר ב-state.json מה פורסם, כדי לא לפרסם פעמיים.

מצבים:
  python post.py make     - רק מייצר סרטונים וכיתובים לתיקייה out/ (בדיקה, בלי פרסום)
  python post.py publish  - מייצר ומפרסם
"""
import polite  # פניות מנומסות – ראו polite.py
import seo
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import utm
import plan
from pathlib import Path

from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
STATE = ROOT / "state.json"
FONT = ROOT / "fonts" / "Heebo.ttf"
if not FONT.exists():
    FONT = ROOT / "Heebo.ttf"

FEED_URL = os.environ.get("FEED_URL", "").strip()
SHOW_URL = os.environ.get("SHOW_URL", "https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob").strip()
MAX_PER_RUN = int(os.environ.get("MAX_PER_RUN", "3"))
MAX_FULL_PER_RUN = int(os.environ.get("MAX_FULL_PER_RUN", "2"))  # פרקים מלאים ליוטיוב בכל ריצה
CLIP_SECONDS = int(os.environ.get("CLIP_SECONDS", "35"))  # 35 שניות (16.12.2026: צפייה ממוצעת 37 שניות – קצר יותר = יותר צופים עד הסוף)
CLIP_START = int(os.environ.get("CLIP_START", "20"))
TITLE_FILTER = os.environ.get("TITLE_FILTER", "עומדים על הרגליים")

GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")

FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
ZCHUT = "זכות, לא בושה"
REFUA = "רפואה בבית האדם"  # ספר שמע שלישי, קטע ביום (ביקש רם 8.12.2026)
# ספרי השמע שנוספו לסבב ההקראה (9.12.2026): הגדרות מ-books/<slug>/book.json
NEWBOOKS = {json.loads(f.read_text(encoding="utf-8"))["title"]: dict(json.loads(f.read_text(encoding="utf-8")), slug=f.parent.name)
            for f in sorted((Path(__file__).parent / "books").glob("*/book.json"))}
ROTATION = (REFUA, ZCHUT, *NEWBOOKS)  # הספרים שמוקלטים בסבב
# ספרים שהפרסום שלהם ברשתות מושהה (ביקש רם 20.12.2026: "החותם האנושי" יוקלט מחדש אחרי תיקון הספר).
# הפרקים נשארים בפיד; רק הסרטונים, הפוסטים והטלגרם לא בוחרים אותם. להחזרה: מוחקים את השם מכאן.
PAUSED_BOOKS = ()  # "החותם האנושי" חזר לפרסום מההקלטה המתוקנת (בחר רם 30.12.2026: רק לחדש את הפרסום, הישנים נשארים)
REFUA_BOOK_URL = "https://bookpod.co.il/author/%D7%A8%D7%9D-%D7%A9%D7%9E%D7%A8%D7%99%D7%94%D7%95-%D7%9E%D7%A0%D7%A9%D7%94"


def book_name(title):
    for b in ROTATION:
        if title.startswith(b):
            return b
    return "עומדים על הרגליים"


def strip_book(title):
    return re.sub(r"^(" + "|".join(map(re.escape, ("עומדים על הרגליים",) + ROTATION)) + r")\s*[–-]\s*", "", title)

GRAPH = "https://graph.facebook.com/v21.0"
GRAPH_VIDEO = "https://graph-video.facebook.com/v21.0"

YT_CLIENT_ID = os.environ.get("YT_CLIENT_ID", "").strip()
YT_CLIENT_SECRET = os.environ.get("YT_CLIENT_SECRET", "").strip()
YT_REFRESH = os.environ.get("YT_REFRESH_TOKEN", "").strip()

# כתובת ציבורית שממנה אינסטגרם מוריד את הסרטון (נקבעת ב-workflow)
PUBLIC_BASE = os.environ.get("PUBLIC_BASE", "").rstrip("/")

UA = {"User-Agent": "Mozilla/5.0 (omdim-social-bot)"}


# ---------- עזר ----------
def log(*a):
    print(*a, flush=True)


def http(url, data=None, headers=None, timeout=120):
    h = dict(UA)
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with polite.urlopen(req, timeout=timeout) as r:
        return r.read()


def graph_post(path, fields, base=GRAPH):
    fields = dict(fields)
    fields["access_token"] = FB_TOKEN
    body = urllib.parse.urlencode(fields).encode()
    try:
        return json.loads(http(f"{base}/{path}", data=body))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Graph {path}: {e.code} {e.read().decode()[:500]}")


def graph_get(path, params):
    params = dict(params)
    params["access_token"] = FB_TOKEN
    return json.loads(http(f"{GRAPH}/{path}?{urllib.parse.urlencode(params)}"))


def load_state():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {"facebook": [], "instagram": []}


def save_state(s):
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------- 1. פיד ----------
def read_feed():
    if not FEED_URL and not (ROOT / "docs" / "feed.xml").exists():
        sys.exit("חסר FEED_URL (כתובת ה-RSS של התוכנית)")
    local = ROOT / "docs" / "feed.xml"  # הפיד שלנו ב-GitHub: קוראים מהקובץ, בלי לחכות לעדכון האתר
    root = ET.fromstring(local.read_bytes() if local.exists() else http(FEED_URL))
    ns = {"itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd"}
    show_img = ""
    im = root.find("channel/itunes:image", ns)
    if im is not None:
        show_img = im.get("href", "")
    items = []
    for it in root.findall("channel/item"):
        enc = it.find("enclosure")
        img = it.find("itunes:image", ns)
        items.append({
            "guid": (it.findtext("guid") or it.findtext("link") or "").strip(),
            "title": clean(it.findtext("title")),
            "desc": clean(it.findtext("description")),
            "link": (it.findtext("link") or "").strip(),
            "audio": enc.get("url") if enc is not None else "",
            "image": (img.get("href") if img is not None else "") or show_img,
            "date": it.findtext("pubDate") or "",
        })
    items.reverse()  # מהישן לחדש
    # פרקי הספר מסומנים ב-episodes.json (book=omdim). הכותרות כבר לא מתחילות בשם הספר.
    book = set()
    db = ROOT / "episodes.json"
    if db.exists():
        book = {i["guid"] for i in json.loads(db.read_text(encoding="utf-8"))["items"] if i.get("book") in ("omdim", "zchut", "refua", *[c["slug"] for c in NEWBOOKS.values()])}
    return [i for i in items if i["audio"] and (i["guid"] in book or TITLE_FILTER in i["title"])
            and not i["title"].startswith(PAUSED_BOOKS)]


def daily_pick(todo, n):
    """לפי סדר ההקראה המעגלית (ביקש רם 8.12.2026): הקטעים של הספרים שמוקלטים עכשיו
    ("רפואה בבית האדם", "זכות, לא בושה" ובהמשך ספר שלישי) מתפרסמים בסדר שבו הוקלטו.
    מקום פנוי הולך ל"עומדים על הרגליים"."""
    pri = tuple(x.strip() for x in os.environ.get("PRIORITY_BOOK", "").split(",") if x.strip())
    if pri:  # הפעלה ידנית לספר מסוים (למשל פרק חדש של "החותם האנושי", 12.12.2026)
        first = [e for e in todo if e["title"].startswith(pri)]
        if first:
            return first[:n]
    # ספר שפרקיו משוחררים פרק ביום (ביקש רם 16.12.2026): הפרק הבא שלו תמיד נכנס לפוסט של היום
    daily_books = ("החותם האנושי",)
    lead = []
    for b in daily_books:
        e1 = next((e for e in todo if e["title"].startswith(b)), None)
        if e1:
            lead.append(e1)
    todo = lead + [e for e in todo if e not in lead]
    new = [e for e in todo if e["title"].startswith(ROTATION)]
    oo = [e for e in todo if not e["title"].startswith(ROTATION)]
    return (new + oo)[:n]

# ---------- 2. כיתוב ----------
def caption_for(ep):
    link = ep["link"] or SHOW_URL
    if ep["title"].startswith(ZCHUT):  # ספר השמע "זכות, לא בושה" (סל שיקום) - כיתוב קבוע, בלי Gemini
        return (f"🎧 פרק חדש בספר השמע \"זכות, לא בושה – המדריך הפשוט לסל שיקום\"\n{strip_book(ep['title'])}\n\n"
                f"{ep['desc'][:300]}\n\nלהאזנה בספוטיפיי: {link}\n📖 הספר המלא לקריאה חינם: " + utm.tag("https://r0542829332-code.github.io/omdim-social/zchut/", "facebook", "episode") + "\n\n"
                "המידע כללי ואינו ייעוץ רפואי או משפטי. במצוקה רגשית: ער\"ן 1201.\n\n#סל_שיקום #בריאות_הנפש #זכויות #שיקום_בקהילה #זכות_לא_בושה")
    for bt, c in NEWBOOKS.items():  # הספרים שנוספו 9.12.2026 - כיתוב קבוע, בלי Gemini
        if ep["title"].startswith(bt):
            return (f"🎧 קטע חדש בספר השמע \"{bt}\" – {c['about']}\n"
                    f"{strip_book(ep['title'])}\n\n🎧 להאזנה בספוטיפיי: {link}\n{c.get('store_label', '📖 הספר המודפס')}: {c['url']}\n\n"
                    f"{c['closing']}\n\n{c['hashtags']}")
    if ep["title"].startswith(REFUA):  # "רפואה בבית האדם" - כיתוב קבוע, בלי Gemini
        return (f"🎧 קטע חדש בספר השמע \"רפואה בבית האדם\" – איך הבית משפיע על הבריאות, ומה אפשר לתקן בבית ובגוף\n"
                f"{strip_book(ep['title'])}\n\n{ep['desc'][:300]}\n\n🎧 להאזנה בספוטיפיי: {link}\n"
                f"📖 הספר המודפס: {REFUA_BOOK_URL}\n\n"
                "המידע נועד להעשרה בלבד ואינו מחליף ייעוץ רפואי.\n\n"
                "#רפואה_בבית_האדם #ספר_שמע #בית_בריא #בריאות #צ׳יגונג #רפואה_סינית #חמשת_היסודות #איכות_חיים")
    omdim_extra = ("\n🌱 אתגר 21 יום, בחינם: " + utm.tag("https://r0542829332-code.github.io/omdim-social/challenge/", "facebook", "episode")
                   + "\n📖 הספר המודפס בבוקפוד: https://bookpod.co.il/book/%D7%A2%D7%95%D7%9E%D7%93%D7%99%D7%9D-%D7%A2%D7%9C-%D7%94%D7%A8%D7%92%D7%9C%D7%99%D7%9D-34836"
                   + "\n✈️ ערוץ הטלגרם: https://t.me/omdim_al_haraglayim")
    base_tags = "#עומדים_על_הרגליים #ספר_שמע #שיווי_משקל #צ׳יקונג #טאי_צ׳י #בריאות #גיל_הזהב #הליכה_בטוחה"
    if GEMINI_KEY:
        prompt = (
            "כתוב פוסט קצר בעברית לפייסבוק ולאינסטגרם, שמזמין להאזין לפרק חדש מספר השמע "
            "'עומדים על הרגליים' של רם שמריהו מנשה (תרגול יציבות, שיווי משקל והליכה בטוחה, בהשראת צ׳יקונג וטאי צ׳י). "
            "3 עד 5 שורות, חם ואישי, בלי הבטחות רפואיות, עם שאלה אחת לקהל בסוף. בלי האשטגים ובלי קישורים - אני אוסיף אותם.\n\n"
            f"כותרת הפרק: {ep['title']}\nתיאור הפרק: {ep['desc'][:800]}"
        )
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
        for attempt, model in enumerate([GEMINI_MODEL, "gemini-flash-lite-latest"]):
            try:
                r = json.loads(http(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=body, headers={"Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY}, timeout=30))
                text = r["candidates"][0]["content"]["parts"][0]["text"].strip()
                if text:
                    return f"{text}\n\n🎧 להאזנה בספוטיפיי: {link}{omdim_extra}\n\n{base_tags}"
            except Exception as e:
                log(f"Gemini ({model}) נכשל:", e)
                time.sleep(3)
        log("משתמש בכיתוב מתבנית")
    return (f"🎧 פרק חדש בספר השמע \"עומדים על הרגליים\"\n{ep['title']}\n\n"
            f"{ep['desc'][:300]}\n\nלהאזנה בספוטיפיי: {link}{omdim_extra}\n\n{base_tags}")


# ---------- 3. סרטון ----------
def wrap_rtl(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(get_display(t), font=font) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def overlay_png(title, path):
    W, H = 1080, 1920
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f_big = ImageFont.truetype(str(FONT), 76, layout_engine=ImageFont.Layout.BASIC)
    f_big.set_variation_by_name("Bold")
    f_small = ImageFont.truetype(str(FONT), 46, layout_engine=ImageFont.Layout.BASIC)
    f_small.set_variation_by_name("Medium")
    f_cta = ImageFont.truetype(str(FONT), 52, layout_engine=ImageFont.Layout.BASIC)
    f_cta.set_variation_by_name("Bold")

    def center(text, font, y, fill=(255, 255, 255, 255)):
        vis = get_display(text)
        w = d.textlength(vis, font=font)
        d.text(((W - w) / 2, y), vis, font=font, fill=fill, stroke_width=3, stroke_fill=(0, 0, 0, 180))

    center(f"ספר שמע · {book_name(title)}", f_small, 150, (255, 214, 140, 255))
    t = strip_book(title)
    y = 250
    for line in wrap_rtl(d, t, f_big, W - 140)[:3]:
        center(line, f_big, y)
        y += 100
    center("האזינו לפרק המלא בספוטיפיי", f_cta, 1660, (30, 215, 96, 255))
    center("רם שמריהו מנשה", f_small, 1750, (230, 230, 230, 255))
    img.save(path)


def _vtt_cues(guid, start, length):
    """כתוביות מהתמלול (docs/transcripts/<guid>.vtt) לקטע של הסרטון הקצר: [(מ, עד, טקסט)] בזמן של הקטע."""
    f = ROOT / "docs" / "transcripts" / f"{guid}.vtt"
    if not f.exists():
        return []
    def sec(t):
        h, m, s_ = t.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s_)
    cues = []
    for block in f.read_text(encoding="utf-8").split("\n\n"):
        lines = [l for l in block.strip().splitlines() if l.strip()]
        if len(lines) < 2 or "-->" not in lines[0]:
            continue
        a, b = [sec(x.strip().split(" ")[0]) for x in lines[0].split("-->")]
        a, b = a - start, b - start
        if b <= 0 or a >= length:
            continue
        cues.append((max(0.0, a), min(float(length), b + 0.25), " ".join(lines[1:])))
    return cues


def refua_chapters(ep):
    """פרקים (חותמות זמן) לתיאור ביוטיוב – לפי הכותרות בטקסט של הקטע והזמנים בתמלול (ביקש רם 8.12.2026).
    כללי יוטיוב: מתחיל ב-0:00, לפחות 3 פרקים, כל פרק לפחות 10 שניות."""
    try:
        it = next(i for i in json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))["items"] if i["guid"] == ep["guid"])
        txt = (ROOT / "refua" / "audio" / "text" / f"{int(it['episode']):02d}.txt").read_text(encoding="utf-8")
    except Exception:
        return ""
    cues = _vtt_cues(ep["guid"], 0, 10 ** 6)
    if not cues:
        return ""
    norm = lambda t: re.sub(r"[^א-ת0-9 ]", " ", t).split()
    heads = [l.strip() for l in txt.splitlines()[3:] if 3 <= len(l.strip()) <= 60 and not l.strip().endswith((".", ":", "?", "!", ","))]
    flat = []  # (זמן, מילה) לכל המילים בתמלול
    for a, b, t in cues:
        for w in norm(t):
            flat.append((a, w))
    words = [w for _, w in flat]
    out, pos, last = [(0, "פתיחה")], 0, 0
    for h in heads:
        key = norm(h)[:3]
        if len(key) < 2:
            continue
        for k in range(pos, len(words) - len(key) + 1):
            if words[k:k + len(key)] == key:
                t = int(flat[k][0])
                if t - last >= 10:
                    out.append((t, h)); last = t
                pos = k + len(key)
                break
    if len(out) < 3:
        return ""
    return "פרקים:\n" + "\n".join(f"{t // 60}:{t % 60:02d} {h}" for t, h in out) + "\n\n"


HOOKS = ("רגע לפני שאתם גוללים…", "דבר אחד שכדאי לדעת:", "דקה אחת שיכולה לשנות את היום:",
         "מה שאף אחד לא סיפר לכם:", "שווה לעצור לשנייה:")


def hook_png(title, idx, path):
    """פתיחה חזקה לשתי השניות הראשונות (ביקש רם 10.12.2026, בהשראת 'פרק 2' שהצליח פי 4): משפט מסקרן גדול במרכז."""
    W, H = 1080, 1920
    img = Image.new("RGBA", (W, H), (8, 10, 24, 228))
    d = ImageDraw.Draw(img)
    f1 = ImageFont.truetype(str(FONT), 70, layout_engine=ImageFont.Layout.BASIC); f1.set_variation_by_name("Bold")
    f2 = ImageFont.truetype(str(FONT), 96, layout_engine=ImageFont.Layout.BASIC); f2.set_variation_by_name("Bold")
    lines = [(HOOKS[idx % len(HOOKS)], f1, (255, 214, 140, 255))] + [(l, f2, (255, 255, 255, 255)) for l in wrap_rtl(d, strip_book(title), f2, W - 120)[:3]]
    y = 820 - 65 * len(lines)
    for t, f, col in lines:
        vis = get_display(t)
        w = d.textlength(vis, font=f)
        d.text(((W - w) / 2, y), vis, font=f, fill=col, stroke_width=4, stroke_fill=(0, 0, 0, 220))
        y += 130
    img.save(path)


def caption_png(text, path):
    """כתובית אחת בעברית (מימין לשמאל) על רקע כהה שקוף, ברוחב הסרטון האנכי."""
    img = Image.new("RGBA", (1080, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(FONT), 58, layout_engine=ImageFont.Layout.BASIC)
    font.set_variation_by_name("Bold")
    lines = wrap_rtl(d, text, font, 960)[:3]
    h = 76 * len(lines) + 30
    y0 = 260 - h
    d.rounded_rectangle([40, y0, 1040, 250], radius=28, fill=(0, 0, 0, 165))
    for i, ln in enumerate(lines):
        vis = get_display(ln)
        w = d.textlength(vis, font=font)
        d.text(((1080 - w) / 2, y0 + 14 + i * 76), vis, font=font, fill=(255, 255, 255, 255))
    img.save(path)


def make_video(ep, idx):
    OUT.mkdir(exist_ok=True)
    stem = f"ep_{idx:03d}"
    audio, cover, ov, mp4 = OUT / f"{stem}.mp3", OUT / f"{stem}.jpg", OUT / f"{stem}_ov.png", OUT / f"{stem}.mp4"
    if mp4.exists():
        return mp4
    audio.write_bytes(http(ep["audio"], timeout=300))
    cover.write_bytes(http(ep["image"]) if ep["image"] else (ROOT / "cover.jpg").read_bytes())
    overlay_png(ep["title"], ov)
    # רקע מ-Gemini (נוצר פעם בשבוע דרך המנוי של רם ונשמר ב-backgrounds/<ספר>/). אם אין - הכריכה המטושטשת.
    bgdir = ROOT / "backgrounds" / ("zchut" if ep["title"].startswith(ZCHUT) else "omdim" if not ep["title"].startswith(ROTATION) else "_cover_only")
    bgs = sorted(bgdir.glob("*.jpg")) if bgdir.exists() else []
    bg_in = str(bgs[idx % len(bgs)]) if bgs else str(cover)
    bg_f = ("[3:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.18[bg];" if bgs else
            "[3:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:5,eq=brightness=-0.25[bg];")
    # כתוביות בעברית מהתמלול (ביקש רם 7.12.2026): רוב הצופים גוללים בלי קול
    allc = _vtt_cues(ep["guid"], CLIP_START, CLIP_SECONDS + 8)
    # לסיים בסוף משפט, בין 30 ל-40 שניות – רגע שמשאיר סקרנות להמשך
    ends = [b for a, b, t in allc if 30 <= b <= 40 and t.rstrip().endswith((".", "?", "!", "…", ":"))]
    clip_len = min(ends, key=lambda b: abs(b - CLIP_SECONDS)) if ends else CLIP_SECONDS
    cues = [(a, min(b, clip_len), t) for a, b, t in allc if a < clip_len][:40]
    cues = [(max(a, 2.2), b, t) for a, b, t in cues if b > 2.2]  # שתי השניות הראשונות שמורות לפתיחה
    hk = OUT / f"{stem}_cap_hook.png"
    hook_png(ep["title"], idx, hk)
    cap_inputs, cap_flt, last = ["-loop", "1", "-i", str(hk)], "", "c0"
    cap_flt = ";[c0][4:v]overlay=0:0:enable='lt(t,2.2)'[h0]"
    last = "h0"
    for i, (a, b, txt) in enumerate(cues):
        png = OUT / f"{stem}_cap{i}.png"
        caption_png(txt, png)
        cap_inputs += ["-loop", "1", "-i", str(png)]
        nxt = f"c{i + 1}"
        cap_flt += f";[{last}][{5 + i}:v]overlay=0:1150:enable='between(t,{a:.2f},{b:.2f})'[{nxt}]"
        last = nxt
    flt = (
        bg_f +
        "[1:v]scale=820:820[fg];"
        "[0:a]showwaves=s=900x240:mode=cline:draw=full:scale=sqrt:colors=#FFD68C:rate=30,format=rgba[wave];"
        "[bg][fg]overlay=(W-w)/2:560[a];"
        "[a][wave]overlay=(W-w)/2:1410[b];"
        "[b][2:v]overlay=0:0[c0]" + cap_flt + f";[{last}]format=yuv420p[v]"
    )
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-ss", str(CLIP_START), "-t", f"{clip_len:.2f}", "-i", str(audio),
           "-loop", "1", "-i", str(cover), "-loop", "1", "-i", str(ov), "-loop", "1", "-i", bg_in,
           *cap_inputs,
           "-filter_complex", flt + f";[0:a]afade=t=out:st={max(clip_len - 0.8, 0):.2f}:d=0.8[aout]", "-map", "[v]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-r", "30",
           "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
           "-t", f"{clip_len:.2f}", "-shortest", "-movflags", "+faststart", str(mp4)]
    subprocess.run(cmd, check=True)
    audio.unlink(missing_ok=True)
    for f in OUT.glob(f"{stem}_cap*.png"):
        f.unlink(missing_ok=True)
    return mp4


def overlay_wide(title, path):
    """כותרת לסרטון המלא (1280x720)."""
    W, H = 1280, 720
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    big = ImageFont.truetype(str(FONT), 54, layout_engine=ImageFont.Layout.BASIC)
    big.set_variation_by_name("Bold")
    small = ImageFont.truetype(str(FONT), 32, layout_engine=ImageFont.Layout.BASIC)
    small.set_variation_by_name("Medium")

    def right(text, f, y, fill):
        vis = get_display(text)
        d.text((W - 60 - d.textlength(vis, font=f), y), vis, font=f, fill=fill, stroke_width=2, stroke_fill=(0, 0, 0, 160))

    right(f"ספר שמע · {book_name(title)}", small, 110, (255, 214, 140, 255))
    y = 170
    t = strip_book(title)
    for line in wrap_rtl(d, t, big, 640)[:3]:
        right(line, big, y, (255, 255, 255, 255))
        y += 72
    right("רם שמריהו מנשה", small, y + 20, (230, 230, 230, 255))
    img.save(path)


def make_full_video(ep, idx):
    """סרטון ארוך ליוטיוב: הכריכה, כותרת וגל קול לאורך כל הפרק."""
    OUT.mkdir(exist_ok=True)
    stem = f"full_{idx:03d}"
    audio, cover, ov, mp4 = OUT / f"{stem}.mp3", OUT / f"{stem}.jpg", OUT / f"{stem}_ov.png", OUT / f"{stem}.mp4"
    if mp4.exists():
        return mp4
    audio.write_bytes(http(ep["audio"], timeout=600))
    rc = ROOT / "refua" / "cover.jpg"
    nb = NEWBOOKS.get(book_name(ep["title"]))
    if nb and (ROOT / "books" / nb["slug"] / "cover.jpg").exists():
        rc = ROOT / "books" / nb["slug"] / "cover.jpg"
    cover.write_bytes((rc if ep["title"].startswith(ROTATION[:1] + tuple(NEWBOOKS)) and rc.exists() else ROOT / "cover.jpg").read_bytes())
    overlay_wide(ep["title"], ov)
    flt = ("[1:v]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,boxblur=30:5,eq=brightness=-0.3[bg];"
           "[1:v]scale=420:420[fg];"
           "[0:a]showwaves=s=1160x150:mode=cline:draw=full:scale=sqrt:colors=#FFD68C:rate=15,format=rgba[wave];"
           "[bg][fg]overlay=60:90[a];[a][2:v]overlay=0:0[b];[b][wave]overlay=60:545,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-loop", "1", "-i", str(cover),
                    "-loop", "1", "-i", str(ov), "-filter_complex", flt, "-map", "[v]", "-map", "0:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-r", "15",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-shortest", "-movflags", "+faststart", str(mp4)],
                   check=True)
    for f in (audio, ov):
        f.unlink(missing_ok=True)
    return mp4


# ---------- 4. פרסום ----------
def post_facebook_reel(mp4, caption):
    """ריל בפייסבוק דרך ה-API הרשמי (video_reels): התחלה, העלאה, פרסום. סרטון אנכי 9:16 עד 90 שניות."""
    start = graph_post(f"{FB_PAGE_ID}/video_reels", {"upload_phase": "start"})
    vid = start["video_id"]
    data = Path(mp4).read_bytes()
    try:
        http(start.get("upload_url") or f"https://rupload.facebook.com/video-upload/v21.0/{vid}", data=data,
             headers={"Authorization": f"OAuth {FB_TOKEN}", "offset": "0", "file_size": str(len(data))}, timeout=600)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Facebook Reel upload: {e.code} {e.read().decode()[:400]}")
    graph_post(f"{FB_PAGE_ID}/video_reels", {"upload_phase": "finish", "video_id": vid,
                                             "video_state": "PUBLISHED", "description": caption})
    return vid


def post_facebook(mp4, caption):
    try:
        return post_facebook_reel(mp4, caption)
    except Exception as e:
        log("ריל בפייסבוק נכשל, מפרסם כסרטון רגיל:", str(e)[:300])
    return post_facebook_video(mp4, caption)


def post_facebook_video(mp4, caption):
    with open(mp4, "rb") as f:
        data = f.read()
    boundary = "----omdim" + str(int(time.time()))
    parts = []
    for k, v in {"description": caption, "access_token": FB_TOKEN}.items():
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"source\"; filename=\"{mp4.name}\"\r\n"
                 f"Content-Type: video/mp4\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    try:
        r = http(f"{GRAPH_VIDEO}/{FB_PAGE_ID}/videos", data=b"".join(parts),
                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"}, timeout=600)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Facebook: {e.code} {e.read().decode()[:500]}")
    return json.loads(r).get("id")


def post_instagram(mp4, caption):
    if not PUBLIC_BASE:
        raise RuntimeError("חסר PUBLIC_BASE - אינסטגרם צריך כתובת ציבורית לסרטון")
    url = f"{PUBLIC_BASE}/{mp4.name}"
    c = graph_post(f"{IG_USER_ID}/media", {"media_type": "REELS", "video_url": url,
                                            "caption": caption[:2200], "share_to_feed": "true"})
    cid = c["id"]
    for _ in range(60):  # עד 10 דקות
        time.sleep(10)
        st = graph_get(cid, {"fields": "status_code,status"})
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram processing error: {st}")
    else:
        raise RuntimeError("Instagram: הסרטון לא סיים עיבוד בזמן")
    return graph_post(f"{IG_USER_ID}/media_publish", {"creation_id": cid}).get("id")


def tiktok_handoff(mp4, cap, title):
    """טיקטוק לא מאשר אפליקציה לשימוש אישי, ולכן (ביקש רם 16.12.2026) הסרטון היומי נשלח לרם בבוט הטלגרם,
    והוא מעלה אותו לטיקטוק מהטלפון. פעם אחת ביום, רק לצ'אט הפרטי שלו."""
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not tok:
        return "אין טוקן טלגרם"
    try:
        import challenge
        chat = challenge.load().get("report_chat")
    except Exception as e:
        return f"קריאת הצ'אט נכשלה: {e}"
    if not chat:
        return "רם עוד לא נרשם לבוט"
    text = cap.replace("https://", "").strip()
    head = f"📱 הסרטון של היום לטיקטוק – {title}\nשמרו את הסרטון והעלו אותו לטיקטוק. הכיתוב מוכן בהודעה הבאה (לחיצה ארוכה ← העתקה)."
    b = "----tt" + str(int(time.time()))
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
             for k, v in {"chat_id": chat, "caption": head[:1000], "supports_streaming": "true"}.items()]
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="video"; filename="tiktok.mp4"\r\nContent-Type: video/mp4\r\n\r\n'.encode()
                 + Path(mp4).read_bytes() + f"\r\n--{b}--\r\n".encode())
    try:
        http(f"https://api.telegram.org/bot{tok}/sendVideo", data=b"".join(parts),
             headers={"Content-Type": f"multipart/form-data; boundary={b}"}, timeout=300)
        time.sleep(2)
        tiktok_text = (text + "\n\n🔗 הקישור בפרופיל\n#עומדים_על_הרגליים #שיווי_משקל #גיל_הזהב #בריאות #fyp")[:2200]
        http(f"https://api.telegram.org/bot{tok}/sendMessage",
             data=urllib.parse.urlencode({"chat_id": chat, "text": tiktok_text[:4000], "disable_web_page_preview": "true"}).encode())
        return "נשלח"
    except Exception as e:
        return f"שליחה נכשלה: {str(e)[:200]}"


def yt_access_token():
    body = urllib.parse.urlencode({"client_id": YT_CLIENT_ID, "client_secret": YT_CLIENT_SECRET,
                                   "refresh_token": YT_REFRESH, "grant_type": "refresh_token"}).encode()
    return json.loads(http("https://oauth2.googleapis.com/token", data=body))["access_token"]


# הזמנה להירשם וקישורים בסוף כל תיאור ביוטיוב (ביקש רם 6.12.2026)
YT_GIFT_TOP = ("🎁 מתנה חינם – 7 תרגילי בוקר לשיווי משקל (PDF): "
               "https://r0542829332-code.github.io/omdim-social/subscribe/?utm_source=youtube&utm_medium=social&utm_campaign=gift_top\n\n")  # 16.12.2026
YT_FOOTER = ("\n\n━━━━━━━━━━\n🔔 להרשמה לערוץ: https://www.youtube.com/channel/UCp42msKfLL-Tm70Fm-X0PCQ?sub_confirmation=1\n"
             "🌐 כל הספרים, ההרצאות ומוצרי האלוורה: https://r0542829332-code.github.io/omdim-social/?utm_source=youtube&utm_medium=social&utm_campaign=description\n"
             "🎧 ספרי השמע בספוטיפיי: https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob\n"
             "🌱 אתגר 21 יום בטלגרם, בחינם: https://r0542829332-code.github.io/omdim-social/challenge/?utm_source=youtube&utm_medium=social&utm_campaign=description\n"
             "📸 תרגיל קצר כל יום באינסטגרם: https://www.instagram.com/r0542829332/")  # הפניה מיוטיוב לאינסטגרם (13.12.2026)


def post_youtube(mp4, title, caption, full=False, yt_title=None, tags=None):
    tok = yt_access_token()
    t = strip_book(title)
    bn = book_name(title)
    yt_title = yt_title or seo.seo_title(t, bn, full=full)  # כולל ביטוי חיפוש (10.12.2026)
    meta = {"snippet": {"title": yt_title[:100],
                        "description": (YT_GIFT_TOP + caption.rstrip() + YT_FOOTER)[:4900], "categoryId": "26",
                        "defaultLanguage": "he", "tags": tags or (["זכות לא בושה", "סל שיקום", "בריאות הנפש", "ספר שמע"] if bn == ZCHUT else NEWBOOKS[bn]["tags"] if bn in NEWBOOKS else ["רפואה בבית האדם", "בית בריא", "צ'יגונג", "ספר שמע"] if bn == REFUA else ["עומדים על הרגליים", "שיווי משקל", "צ'יקונג", "ספר שמע"])},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    if bn in NEWBOOKS and NEWBOOKS[bn].get("synthetic"):
        # הצהרה ביוטיוב שהקריינות נוצרה בבינה מלאכותית, לפי כללי יוטיוב (17.12.2026)
        meta["status"]["containsSyntheticMedia"] = True
    data = mp4.read_bytes()
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta).encode(), method="POST",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))})
    try:
        with polite.urlopen(req, timeout=60) as r:
            loc = r.headers["Location"]
        up = urllib.request.Request(loc, data=data, method="PUT", headers={"Content-Type": "video/mp4"})
        with polite.urlopen(up, timeout=600) as r:
            return json.loads(r.read()).get("id")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"YouTube: {e.code} {e.read().decode()[:400]}")


# ---------- ראשי ----------
def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "make"
    state = load_state()
    eps = read_feed()
    log(f"בפיד {len(eps)} פרקים")
    _extra = bool(os.environ.get("PRIORITY_BOOK", "").strip())  # בקשה מפורשת של רם לפרסום מיידי: לא נחסם ולא חוסם את הפוסט הרגיל
    targets = []
    if FB_PAGE_ID and FB_TOKEN:
        targets.append("facebook")
    if IG_USER_ID and FB_TOKEN:
        targets.append("instagram")
    if YT_CLIENT_ID and YT_CLIENT_SECRET and YT_REFRESH:
        targets.append("youtube")
    if plan.card_day() and not _extra:  # היום היצירה בשאר הרשתות היא כרטיס (content_post.py); סרטון – רק ליוטיוב. ראו plan.py
        targets = [t for t in targets if t == "youtube"]
    if not targets:
        if mode == "publish":
            sys.exit("אין פרטי חיבור (FB_PAGE_ID / FB_PAGE_TOKEN / IG_USER_ID / YT) - אין לאן לפרסם")
        targets = ["facebook"]
    # לכל רשת הקטע הבא שעוד לא עלה בה (בדרך כלל אותו קטע בכולן), כדי שאף רשת לא תישאר ריקה
    todo, where = [], {}
    for t in targets:
        for e in daily_pick([e for e in eps if e["guid"] not in state.get(t, [])], MAX_PER_RUN):
            if e["guid"] not in where:
                todo.append(e)
            where.setdefault(e["guid"], []).append(t)
    # פוסט אחד ביום בלבד (ביקש רם 3.12.2026): אם כבר פורסם היום (שעון ישראל), לא מפרסמים שוב.
    _today = plan.today()
    if mode == "publish" and state.get("last_post_date") == _today and not _extra:
        log("כבר פורסם פוסט היום - מדלג")
        todo = []
    elif mode == "publish" and todo and not _extra:
        state["last_post_date"] = _today
    if not todo:
        log("אין פרקים חדשים לסרטונים קצרים")
    errors = []
    for ep in todo:
        idx = eps.index(ep) + 1
        log(f"--- {ep['title']}")
        mp4 = make_video(ep, idx)
        cap_file = OUT / f"{mp4.stem}.txt"
        cap = cap_file.read_text(encoding="utf-8") if cap_file.exists() else caption_for(ep)
        cap_file.write_text(cap, encoding="utf-8")
        if mode != "publish":
            log(f"נוצר {mp4.name} (מצב בדיקה, בלי פרסום)")
            continue
        for t in where[ep["guid"]]:
            kind = "creation_youtube" if t == "youtube" else "creation"
            try:
                if t == "facebook":
                    pid = post_facebook(mp4, cap)
                elif t == "instagram":
                    pid = post_instagram(mp4, cap)
                else:
                    pid = post_youtube(mp4, ep["title"], cap)
                state.setdefault(t, []).append(ep["guid"])
                plan.log(state, kind, ep["title"], ok=[t])
                save_state(state)
                log(f"פורסם ב-{t}: {pid}")
            except Exception as e:
                errors.append(f"{t}: {ep['title']}: {e}")
                plan.log(state, kind, ep["title"], bad=[t])
                save_state(state)
                log("שגיאה:", errors[-1])
    # טיקטוק: הסרטון הקצר הראשון של היום נשלח לרם בטלגרם (16.12.2026)
    if mode == "publish" and todo and not _extra and state.get("tiktok_sent") != _today:
        ep0 = todo[0]
        try:
            mp0 = make_video(ep0, eps.index(ep0) + 1)
            capf = OUT / f"{mp0.stem}.txt"
            res = tiktok_handoff(mp0, capf.read_text(encoding="utf-8") if capf.exists() else caption_for(ep0), ep0["title"])
            log("טיקטוק (שליחה לרם):", res)
            if res == "נשלח":
                state["tiktok_sent"] = _today
                save_state(state)
        except Exception as e:
            log("טיקטוק נכשל:", e)
    # פרקים מלאים ליוטיוב (סרטון ארוך: כריכה + כל הפרק), בנפרד מהסרטונים הקצרים
    if mode == "publish" and "youtube" in targets:
        full_todo = [e for e in eps if e["guid"] not in state.get("youtube_full", [])]
        full_todo = sorted(full_todo, key=lambda e: 0 if e["title"].startswith(ROTATION) else 1)[:MAX_FULL_PER_RUN]  # הספרים החדשים קודם
        for ep in full_todo:
            try:
                mp4 = make_full_video(ep, eps.index(ep) + 1)
                nb = NEWBOOKS.get(book_name(ep["title"]))
                if nb:
                    desc = (f"{ep['title']}\n\n{ep['desc'][:1500]}\n\n🎧 התוכנית בספוטיפיי: {SHOW_URL}\n"
                            f"📖 הספר המודפס: {nb['url']}\n\n{nb['hashtags']}")
                elif ep["title"].startswith(REFUA):
                    desc = (f"{ep['title']}\n\n{refua_chapters(ep)}{ep['desc'][:1500]}\n\n🎧 התוכנית בספוטיפיי: {SHOW_URL}\n"
                            f"📖 הספר המודפס: {REFUA_BOOK_URL}\n\n#רפואה_בבית_האדם #ספר_שמע #בית_בריא #צ׳יגונג #רפואה_סינית")
                else:
                  desc = (f"{ep['title']}\n\n{ep['desc'][:1500]}\n\n"
                        f"🎧 להאזנה לכל הפרקים בספוטיפיי, לפי הסדר: https://open.spotify.com/playlist/5VSE3M9XYJgpyexes8HXko\n"
                        f"🎧 התוכנית בספוטיפיי: {SHOW_URL}\n\n"
                        "#עומדים_על_הרגליים #ספר_שמע #שיווי_משקל #צ׳יקונג #טאי_צ׳י #גיל_הזהב")
                vid = post_youtube(mp4, ep["title"], desc, full=True)
                state.setdefault("youtube_full", []).append(ep["guid"])
                save_state(state)
                log(f"פרק מלא ביוטיוב: {vid}")
                mp4.unlink(missing_ok=True)
            except Exception as e:
                errors.append(f"youtube_full: {ep['title']}: {e}")
                log("שגיאה:", errors[-1])
    if errors:
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
