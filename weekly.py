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

    db = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
    book = [i for i in db["items"] if i.get("book") == "omdim"]
    sessions = [i for i in book if i.get("season") == 2]
    new_eps = [i for i in book if i.get("pubDate") and
               dt.datetime.strptime(i["pubDate"][5:16], "%d %b %Y").date() >= week_ago]
    tr_dir = ROOT / "docs" / "transcripts"
    transcribed = sum((tr_dir / f"{i['guid']}.vtt").exists() for i in book)
    state = json.loads((ROOT / "state.json").read_text(encoding="utf-8")) if (ROOT / "state.json").exists() else {}

    out = ["# דוח שבועי – הנכסים של רם", "", f"עודכן: {today.isoformat()}", ""]
    # סקירת הנכסים לפי 28 יום מול 28 הימים שלפניהם, לא "מאז ומעולם" (ביקש רם 1.1.2027)
    import window28
    for ln in window28.lines(html=False):
        out.append(ln if ln.startswith("•") else f"## {ln}" if ln[:1] in "📊👀👥📝" else f"- {ln}")
    wk = window28.weeks("yt_views_total")
    subs = window28.weeks("yt_subscribers")
    if any(w is not None for w in wk):
        out += ["", "## יוטיוב – שבוע אחר שבוע (מהישן לחדש)", "",
                "- צפיות חדשות: " + " → ".join(window28.fmt(w) for w in wk),
                "- מנויים חדשים: " + " → ".join(window28.fmt(w) for w in subs)]
    out += ["", "## הספר", "",
            f"- מפגשים שפורסמו בפיד: {len(sessions)} מתוך 48",
            f"- פרקים חדשים השבוע: {len(new_eps)}" + (f" ({', '.join(i['title'] for i in new_eps)})" if 0 < len(new_eps) <= 6 else ""),
            f"- פרקים עם תמלול: {transcribed} מתוך {len(book)}",
            f"- פורסמו בפייסבוק: {len(state.get('facebook', []))} · באינסטגרם: {len(state.get('instagram', []))}"
            f" · Shorts ביוטיוב: {len(state.get('youtube', []))}",
            f"- מופיע באפל פודקאסטים: {'כן' if last.get('apple_listed') == '1' else 'לא ידוע'}",
            f"- מופיע ב-Podcast Index: {podcast_index()}", ""]
    # YouTube Analytics (נאסף כל בוקר ב-stats.py, מאז 10.12.2026)
    ya_p = ROOT / "stats" / "yt_analytics.json"
    if ya_p.exists():
        ya = json.loads(ya_p.read_text(encoding="utf-8"))
        src = {"SHORTS": "גלילה בשורטס", "YT_SEARCH": "חיפוש ביוטיוב", "RELATED_VIDEO": "סרטונים מוצעים",
               "SUBSCRIBER": "מנויים", "EXT_URL": "קישורים מבחוץ", "YT_CHANNEL": "דף הערוץ", "PLAYLIST": "רשימות השמעה"}
        out += ["## יוטיוב – 28 הימים האחרונים", "",
                f"- צפיות: {ya['views']} · דקות צפייה: {ya['minutes']} · מנויים חדשים: {ya['subs_gained']} · צפייה ממוצעת: {ya['avg_view_seconds']} שניות"
                + (f" (ב-28 הימים שלפני כן: {ya['prev28']['views']} צפיות, {ya['prev28']['minutes']} דקות, {ya['prev28']['subs_gained']} מנויים)" if ya.get("prev28") else ""),
                "- הנצפים ביותר: " + "; ".join(f"{v['title'].split('|')[0].strip()} ({v['views']})" for v in ya["top_videos"][:3]),
                "- מאיפה הגיעו: " + ", ".join(f"{src.get(s['source'], s['source'])} {s['views']}" for s in ya["traffic_sources"][:4]), ""]
        tot = sum(s["views"] for s in ya["traffic_sources"]) or 1
        search = next((s["views"] for s in ya["traffic_sources"] if s["source"] == "YT_SEARCH"), 0)
        if search / tot < 0.1:
            tip = "רק מעט צופים הגיעו מחיפוש – הכותרות מתעדכנות בהדרגה עם ביטויי חיפוש; נבדוק את השינוי בשבוע הבא."
        elif ya["avg_view_seconds"] < 30:
            tip = "הצופים עוזבים מהר – הפתיחה החדשה בשתי השניות הראשונות אמורה לעזור; נשווה בשבוע הבא."
        else:
            tip = f"הסרטון המוביל: \"{ya['top_videos'][0]['title'].split('|')[0].strip()}\" – כדאי להכין עוד קטעים בנושא דומה."
        out += ["## המלצה לשבוע הבא", "", f"- {tip}", ""]
    errs = (last.get("errors") or "").strip()
    if errs:
        short = " | ".join(e.split(":")[0] for e in errs.split(" | "))
        out += ["## נתונים שלא נקראו", "", f"- {short} (פרטים ב-stats/history.csv)", ""]
    OUT.write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))
    send_telegram("\n".join(out))


def send_telegram(md):
    """שולח את הדוח לרם בטלגרם (לאותו צ'אט של דוח הבוקר). בלי טבלת Markdown – טקסט פשוט."""
    import os, urllib.parse, urllib.request
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not tok:
        return
    state = json.loads((ROOT / "state.json").read_text(encoding="utf-8")) if (ROOT / "state.json").exists() else {}
    chat = state.get("report_chat")
    if not chat:
        try:
            import challenge
            chat = challenge.load().get("report_chat")
        except Exception as e:
            print("קריאת מזהה הצ'אט נכשלה:", e)
    if not chat:
        return
    lines = []
    for ln in md.splitlines():
        if ln.startswith("|---"):
            continue
        if ln.startswith("|"):
            c = [x.strip() for x in ln.strip("|").split("|")]
            if c[0] == "מדד":
                continue
            ln = f"• {c[0]}: {c[2]} ({c[3]})"
        lines.append(ln.replace("## ", "📌 ").replace("# ", "📊 "))
    text = "\n".join(lines)[:4000]
    try:
        req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",
                                     data=urllib.parse.urlencode({"chat_id": chat, "text": text, "disable_web_page_preview": "true"}).encode())
        with polite.urlopen(req, timeout=30) as r:
            print("נשלח בטלגרם" if json.loads(r.read()).get("ok") else "שליחה נכשלה")
    except Exception as e:
        print("שליחה לטלגרם נכשלה:", str(e)[:150])


if __name__ == "__main__":
    main()
