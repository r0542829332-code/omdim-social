#!/usr/bin/env python3
"""פרשת השבוע – תוכן יומי (רם ביקש 29.12.2026; 30.12: Gemini כותב, קלוד בודק ושומר).

כל יום: חלק אחד מהפרשה לפי היום בשבוע (ראשון=1 ... שבת=7; החלק השביעי רץ במוצאי שבת).
1) hebcal: הפרשה של השבת הקרובה (מחזור ארץ ישראל) והפסוקים של החלק.
2) ספריא: נוסח הפסוקים בעברית, כדי ש-Gemini יצטט רק מה שכתוב.
3) Gemini: כותרת, פוסט לפייסבוק, נוסח ל-Threads (עד 500 תווים), נוסח לאינסטגרם, תסריט לפרק שמע ותיאור פרק.
4) בדיקות: אורך Threads, קישור לחנות בבוקפוד, עברית בלבד, כל השדות קיימים.
5) שמירה ב-parasha/daily/: קובץ JSON וקובץ בקשת פרסום מוכן ל-Muse. קלוד קורא, בודק ושומר ב-Drive.
שום דבר לא מתפרסם מכאן.

שימוש:  python parasha/parasha_daily.py [--date YYYY-MM-DD] [--aliyah N]
"""
import argparse, datetime, json, os, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import polite  # פניות מנומסות – ראו polite.py

OUT = ROOT / "parasha" / "daily"  # לא out: התיקייה הזאת מוחרגת ב-.gitignore
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest"]
STORE = "https://bookpod.co.il/author/%D7%A8%D7%9D-%D7%A9%D7%9E%D7%A8%D7%99%D7%94%D7%95-%D7%9E%D7%A0%D7%A9%D7%94"
THREADS_MAX = 500
HEB_DAYS = {1: "ראשון", 2: "שני", 3: "שלישי", 4: "רביעי", 5: "חמישי", 6: "שישי", 7: "שבת"}
HEB_PART = {1: "הראשון", 2: "השני", 3: "השלישי", 4: "הרביעי", 5: "החמישי", 6: "השישי", 7: "השביעי"}


def get_json(url):
    r = urllib.request.Request(url, headers={"User-Agent": "omdim-social parasha bot"})
    return json.load(polite.urlopen(r, timeout=60))


def aliyah_for(day):
    # Python: שני=0 ... ראשון=6. ראשון=1 ... שבת=7
    return (day.weekday() + 1) % 7 + 1


def next_shabbat(day):
    return day + datetime.timedelta(days=(5 - day.weekday()) % 7)


def reading(shabbat):
    d = shabbat.isoformat()
    data = get_json(f"https://www.hebcal.com/leyning?cfg=json&start={d}&end={d}&i=on")
    items = [it for it in data.get("items", []) if it.get("fullkriyah")]
    for it in items:
        if it.get("parsha") or "parsha" in str(it.get("type", "")).lower():
            return it
    if items:
        return items[0]
    raise SystemExit(f"לא נמצאה קריאה בתורה לשבת {d} – כנראה שבת של חג. קלוד יחליט מה עושים.")


def ref_of(part):
    """{'k': 'Exodus', 'b': '2:11', 'e': '2:25'} -> 'Exodus 2:11-2:25'"""
    return f"{part['k']} {part['b']}-{part['e']}"


def sefaria_he(part):
    b, e = part["b"], part["e"]
    ref = f"{part['k']}.{b.replace(':', '.')}-{e.replace(':', '.')}"
    d = get_json("https://www.sefaria.org/api/texts/" + urllib.parse.quote(ref) + "?context=0&commentary=0")
    he = d.get("he")
    flat = []

    def walk(x):
        if isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, str):
            flat.append(re.sub(r"<[^>]+>|&[a-z]+;|\{[פס]\}", "", x).strip())
    walk(he)
    text = "\n".join(t for t in flat if t)
    if len(text) < 50:
        raise SystemExit(f"לא התקבל נוסח הפסוקים מספריא ({ref}).")
    return d.get("heRef", ref), text


PROMPT = """אתה כותב תוכן יומי בעברית לרם שמריהו מנשה, מתוך פרשת השבוע.
היום: יום {day_he}, {date}. פרשת {parasha_he}, החלק {part_he} ({heref}).

נוסח הפסוקים של החלק (המקור היחיד שמותר לצטט ממנו):
{verses}

המשימה: תוכן מעניין ומועיל, עם עצה טובה והכוונה לחיים מתוך החלק הזה.
כללים:
1. עברית בלבד. בלי מילים באנגלית ובלי אימוג'י.
2. ציטוט מהתורה רק מילה במילה מהנוסח שלמעלה, במירכאות. בלי להמציא פסוקים, מדרשים או ציטוטים של רבנים.
3. את שם ה' כותבים "ה'". אם בפסוק כתוב "אלהים" אפשר להשאיר.
4. בלי הבטחות רפואיות, בלי טענות על ריפוי, בלי פוליטיקה. שפה חיובית ומכבדת, לכל הגילים.
5. עצה מעשית אחת שאפשר לעשות היום, ושאלה אחת לקוראים לתגובות.
6. בלי כתובות אינטרנט בטקסט (הקישור לחנות נוסף אוטומטית).

החזר JSON בלבד, עם השדות:
- "title": כותרת קצרה (עד 8 מילים), מתוך מילות הפסוק.
- "facebook": פוסט של 120 עד 220 מילים. שורה ראשונה: "פרשת {parasha_he}, החלק {part_he}". פסקאות קצרות. בסוף: "עצה לחיים להיום:" והעצה, ואחריה השאלה לתגובות.
- "threads": גרסה קצרה של אותו פוסט, עד 400 תווים כולל רווחים, בלי האשטגים.
- "script": תסריט לפרק שמע של 2 עד 3 דקות (300 עד 420 מילים), בגוף ראשון של רם, מתחיל ב"שלום, כאן רם שמריהו מנשה". בלי כותרות ובלי סימני עיצוב. בסוף: מה יהיה בחלק הבא (אם זה לא החלק השביעי), הזמנה לעקוב אחרי הערוץ, ומשפט שהספרים של רם נמצאים בחנות שלו בבוקפוד והקישור בתיאור הפרק.
- "episode_description": שני משפטים שמתארים את הפרק.
"""


def gemini(prompt):
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": 0.6, "responseMimeType": "application/json"}}).encode()
    last = None
    for model in MODELS:
        for attempt in range(3):
            try:
                r = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", body,
                    {"Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY})
                d = json.load(polite.urlopen(r, timeout=300))
                t = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).strip()
                if t:
                    return json.loads(re.sub(r"^```(json)?|```$", "", t.strip()).strip())
            except urllib.error.HTTPError as e:
                last = f"{model}: HTTP {e.code} {e.read().decode()[:300]}"
                print(last)
                if e.code in (400, 401, 403):
                    break
                time.sleep(30 * (attempt + 1))
            except Exception as e:
                last = f"{model}: {e}"; print(last); time.sleep(20)
    raise SystemExit(f"Gemini לא החזיר תוכן: {last}")


HASHTAGS = "#פרשת_שבוע #פרשת_{p} #עצה_לחיים #תורה_לחיים"


def problems(c):
    out = []
    for k in ("title", "facebook", "threads", "script", "episode_description"):
        if not str(c.get(k, "")).strip():
            out.append(f"חסר השדה {k}")
    for k in ("facebook", "threads", "script"):
        t = c.get(k, "")
        he, en = len(re.findall(r"[א-ת]", t)), len(re.findall(r"[A-Za-z]", t))
        if en > max(3, he * 0.02):
            out.append(f"יש אותיות לועזיות בשדה {k}")
        if re.search(r"https?://", t):
            out.append(f"יש כתובת אינטרנט בשדה {k}")
    return out


def build(c, meta):
    p = meta["parasha_he"].replace(" ", "_")
    tags = HASHTAGS.format(p=p)
    fb = f"{c['facebook'].strip()}\n\nהספרים שלי בבוקפוד: {STORE}\n\n{tags}"
    ig = f"{c['facebook'].strip()}\n\nהספרים שלי בבוקפוד – הקישור בפרופיל\n\n{tags}"
    th = f"{c['threads'].strip()}\n\n#פרשת_שבוע #עצה_לחיים"
    if len(th) > THREADS_MAX:
        th = c["threads"].strip()
    desc = (f"{c['episode_description'].strip()}\n"
            f"הספרים של רם שמריהו מנשה בבוקפוד: {STORE}\n"
            "אם הפרק עזר לכם, אשמח שתעקבו אחרי הערוץ ותכתבו תגובה.")
    return fb, ig, th, desc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date"); ap.add_argument("--aliyah", type=int)
    a = ap.parse_args()
    if not GEMINI_KEY:
        raise SystemExit("חסר GEMINI_API_KEY")
    today = (datetime.date.fromisoformat(a.date) if a.date
             else datetime.datetime.now(ZoneInfo("Asia/Jerusalem")).date())
    n = a.aliyah or aliyah_for(today)
    shabbat = next_shabbat(today)
    it = reading(shabbat)
    part = it["fullkriyah"][str(n)]
    heref, verses = sefaria_he(part)
    meta = {"date": today.isoformat(), "shabbat": shabbat.isoformat(), "aliyah": n,
            "parasha_he": re.sub(r"[\u0591-\u05C7]", "", it["name"]["he"]).replace("פרשת", "").strip(), "parasha_en": it["name"]["en"],
            "ref": ref_of(part), "heref": heref}
    print("פרשה:", meta)
    c = gemini(PROMPT.format(day_he=HEB_DAYS[n], date=today.strftime("%d.%m.%Y"), parasha_he=meta["parasha_he"],
                             part_he=HEB_PART[n], heref=heref, verses=verses))
    fb, ig, th, desc = build(c, meta)
    if len(th) > THREADS_MAX:  # ניסיון אחד לקצר
        c2 = gemini(f"קצר את הטקסט הבא לעד 380 תווים כולל רווחים, בעברית בלבד, בלי לשנות ציטוטים. החזר JSON עם השדה \"threads\".\n\n{c['threads']}")
        c["threads"] = c2.get("threads", c["threads"])
        fb, ig, th, desc = build(c, meta)
    issues = problems(c)
    if len(th) > THREADS_MAX:
        issues.append(f"נוסח Threads ארוך מדי ({len(th)} תווים)")
    OUT.mkdir(parents=True, exist_ok=True)
    stem = f"{today.isoformat()}_aliyah{n}"
    record = dict(meta, title=c["title"].strip(), facebook=fb, instagram=ig, threads=th, threads_chars=len(th),
                  script=c["script"].strip(), episode_description=desc, issues=issues, checked_by_claude=False)
    (OUT / f"{stem}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    muse = "\n".join([
        "בקשת פרסום מקלוד", "",
        f"כותרת: {record['title']}", "",
        f"תאריך מועדף: {today.strftime('%d.%m.%Y')}, משבצת פרשת השבוע (13:17)", "",
        "רשתות מבוקשות: פייסבוק / Threads (אינסטגרם רק אם יש תמונה איכותית)", "",
        f"מקור: פרשת השבוע – תוכן יומי. פרשת {meta['parasha_he']}, החלק {HEB_PART[n]} ({heref})", "",
        "טקסט מלא לפרסום (פייסבוק):", "", fb, "",
        f"נוסח ל-Threads (עד 500 תווים; כאן {len(th)}):", "", th, "",
        "נוסח לאינסטגרם (רק עם תמונה):", "", ig, "",
        "תמונה: אין עדיין."])
    if n != 7:  # החלק השביעי: רק ספוטיפיי, יוטיוב וטלגרם במוצאי שבת, בלי Muse (רם, 31.12.2026)
        (OUT / f"{stem}_muse.txt").write_text(muse, encoding="utf-8")
    (OUT / f"{stem}_script.txt").write_text(record["script"] + "\n\n---\nתיאור הפרק:\n" + desc, encoding="utf-8")
    print("נשמר:", stem, "| Threads:", len(th), "תווים | בעיות:", issues or "אין")
    if issues:
        sys.exit(1)


if __name__ == "__main__":
    main()
