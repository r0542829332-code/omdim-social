#!/usr/bin/env python3
"""
דוח שבועי: מסכם את ההתקדמות לקובץ stats/weekly.md (נבנה מחדש בכל ריצה, השבוע האחרון למעלה).

מקורות: stats/history.csv (נאסף כל יום ע"י stats.py), episodes.json, state.json ו-docs/transcripts.
"""
import polite  # פניות מנומסות – ראו polite.py
import csv
import datetime as dt
import json
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HIST = ROOT / "stats" / "history.csv"
OUT = ROOT / "stats" / "weekly.md"
FEED = "https://r0542829332-code.github.io/omdim-social/feed.xml"

LABELS = [
    ("fb_followers", "עוקבים בפייסבוק"),
    ("fb_video_views_28d", "צפיות וידאו בפייסבוק (28 יום)"),
    ("ig_followers", "עוקבים באינסטגרם"),
    ("ig_posts", "פוסטים באינסטגרם"),
    ("yt_subscribers", "מנויים ביוטיוב"),
    ("yt_views_total", "צפיות ביוטיוב (סך הכול)"),
    ("yt_videos", "סרטונים ביוטיוב"),
    ("feed_episodes", "פרקים בפיד"),
    ("fb_scheduled_14d", "ימים עם פוסט מתוזמן (14 יום)"),
]


def num(v):
    try:
        return float(str(v).rstrip("+"))
    except (TypeError, ValueError):
        return None


def fmt(v):
    n = num(v)
    return "—" if n is None else (str(int(n)) if n == int(n) else f"{n:.1f}")


def delta(a, b):
    x, y = num(a), num(b)
    if x is None or y is None:
        return ""
    d = y - x
    return "0" if d == 0 else (f"+{int(d)}" if d > 0 else str(int(d)))


def podcast_index():
    """האם הפיד מופיע ב-Podcast Index (חיפוש ציבורי בלי מפתח, דרך podcastindex.org)."""
    try:
        q = urllib.parse.quote(FEED, safe="")
        req = urllib.request.Request(f"https://podcastindex.org/api/podcasts/byfeedurl?url={q}",
                                     headers={"User-Agent": "omdim-weekly"})
        with polite.urlopen(req, timeout=30) as r:
            d = json.loads(r.read() or b"{}")
        return "כן" if d.get("feed", {}).get("id") else "עדיין לא"
    except Exception:
        return "לא נבדק"


def main():
    rows = list(csv.DictReader(HIST.open(encoding="utf-8"))) if HIST.exists() else []
    today = dt.date.today()
    week_ago = today - dt.timedelta(days=7)
    last = rows[-1] if rows else {}
    base = next((r for r in rows if r["date"] >= week_ago.isoformat()), rows[0] if rows else {})

    db = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
    book = [i for i in db["items"] if i.get("book") == "omdim"]
    sessions = [i for i in book if i.get("season") == 2]
    new_eps = [i for i in book if i.get("pubDate") and
               dt.datetime.strptime(i["pubDate"][5:16], "%d %b %Y").date() >= week_ago]
    tr_dir = ROOT / "docs" / "transcripts"
    transcribed = sum((tr_dir / f"{i['guid']}.vtt").exists() for i in book)
    state = json.loads((ROOT / "state.json").read_text(encoding="utf-8")) if (ROOT / "state.json").exists() else {}

    out = [f"# דוח שבועי – עומדים על הרגליים", "",
           f"עודכן: {today.isoformat()} (השוואה מול {base.get('date', '—')} ועד {last.get('date', '—')})", "",
           "## מספרים", "", "| מדד | לפני שבוע | עכשיו | שינוי |", "|---|---|---|---|"]
    for k, label in LABELS:
        out.append(f"| {label} | {fmt(base.get(k))} | {fmt(last.get(k))} | {delta(base.get(k), last.get(k))} |")
    out += ["", "## הספר", "",
            f"- מפגשים שפורסמו בפיד: {len(sessions)} מתוך 48",
            f"- פרקים חדשים השבוע: {len(new_eps)}" + (f" ({', '.join(i['title'] for i in new_eps)})" if 0 < len(new_eps) <= 6 else ""),
            f"- פרקים עם תמלול: {transcribed} מתוך {len(book)}",
            f"- פורסמו בפייסבוק: {len(state.get('facebook', []))} · באינסטגרם: {len(state.get('instagram', []))}"
            f" · Shorts ביוטיוב: {len(state.get('youtube', []))}",
            f"- מופיע באפל פודקאסטים: {'כן' if last.get('apple_listed') == '1' else 'לא ידוע'}",
            f"- מופיע ב-Podcast Index: {podcast_index()}", ""]
    errs = (last.get("errors") or "").strip()
    if errs:
        short = " | ".join(e.split(":")[0] for e in errs.split(" | "))
        out += ["## נתונים שלא נקראו", "", f"- {short} (פרטים ב-stats/history.csv)", ""]
    OUT.write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
