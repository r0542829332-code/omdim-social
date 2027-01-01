"""לוח מחוונים יומי לכל הנכסים והרשתות של רם (ביקש רם 7.12.2026).

כותב את docs/dashboard/data.json, שהדף docs/dashboard/index.html מציג כמחוונים.
רץ כל בוקר מתוך report.py (ב-GitHub, בחינם, בלי Claude). אפשר גם לבד: python dashboard.py
המספרים נלקחים מ-stats/history.csv, ונתונים נוספים (טלגרם, בלוסקיי, בלוגים) נשמרים כאן לפי תאריך.
"""
import csv, datetime, json
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "docs" / "dashboard" / "data.json"

# שם, עמודה, קבוצה
METRICS = [
    ("עוקבים בפייסבוק", "fb_followers", "רשתות"),
    ("עוקבים באינסטגרם", "ig_followers", "רשתות"),
    ("מנויים ביוטיוב", "yt_subscribers", "רשתות"),
    ("מנויים בטלגרם", "tg_members", "רשתות"),
    ("עוקבים בבלוסקיי", "bsky_followers", "רשתות"),
    ("עוקבים בת'רדס", "th_followers", "רשתות"),
    ("צפיות בפייסבוק (28 יום)", "fb_post_impressions_28d", "צפיות"),
    ("צפיות באינסטגרם (28 יום)", "ig_views_28d", "צפיות"),
    ("חשיפה באינסטגרם (28 יום)", "ig_reach_28d", "צפיות"),
    ("צפיות וידאו בפייסבוק (28 יום)", "fb_video_views_28d", "צפיות"),
    ("צפיות ביוטיוב (סך הכול)", "yt_views_total", "צפיות"),
    ("צפיות ביוטיוב (7 ימים)", "yt_views_7d", "צפיות"),
    ("שעות צפייה ביוטיוב (7 ימים)", "yt_watch_hours_7d", "צפיות"),
    ("מנויים חדשים ביוטיוב (7 ימים)", "yt_subs_gained_7d", "רשתות"),
    ("צפיות ממוצעות לפוסט בטלגרם", "tg_avg_views", "צפיות"),
    ("הורדות הפודקאסט (7 ימים)", "podcast_downloads_7d", "צפיות"),
    ("הורדות הפודקאסט (30 יום)", "podcast_downloads_30d", "צפיות"),
    ("מבקרים באתר ובבלוגים (7 ימים)", "site_visitors_7d", "אתר"),
    ("לחיצות על חנות פוראוור (7 ימים)", "forever_clicks_7d", "אתר"),
    ("לחיצות על ספרים בבוקפוד (7 ימים)", "bookpod_clicks_7d", "אתר"),
    ("נרשמים לניוזלטר (7 ימים)", "signups_7d", "אתר"),
    ("הורדות מתנה – פרקים לדוגמה (7 ימים)", "gift_downloads_7d", "אתר"),
    ("שיתופים בוואטסאפ מהאתר (7 ימים)", "wa_shares_7d", "אתר"),
    ("פרקים בפודקאסט (ספוטיפיי, אפל, אמזון)", "feed_episodes", "תוכן"),
    ("סרטונים ביוטיוב", "yt_videos", "תוכן"),
    ("פוסטים באינסטגרם", "ig_posts", "תוכן"),
    ("פוסטים בפייסבוק (7 ימים)", "fb_posts_7d", "תוכן"),
    ("פוסטים בבלוג עומדים על הרגליים", "blog_omdim", "תוכן"),
    ("פוסטים בבלוג סל שיקום", "blog_zchut", "תוכן"),
    ("פוסטים בבלוסקיי", "bsky_posts", "תוכן"),
]


def _num(v):
    if str(v).endswith("+"):  # "15+" = ספירה חלקית מהפיד הציבורי, לא מספר אמיתי
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def write(extra=None, status=None):
    """extra: מספרים נוספים להיום (tg_members וכו'). status: מצב פרסום, ספר שמע, מבקרים."""
    old = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
        except ValueError:
            old = {}
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=2)).date().isoformat()
    ex_hist = old.get("extra_hist", {})
    if extra:
        ex_hist[today] = {**ex_hist.get(today, {}), **{k: v for k, v in extra.items() if v is not None}}
    ex_hist = dict(sorted(ex_hist.items())[-120:])

    rows = list(csv.DictReader(open(ROOT / "stats" / "history.csv", encoding="utf-8")))[-120:]
    series = {}
    for _, key, _ in METRICS:
        pts = []
        for r in rows:
            v = _num(r.get(key)) if key in r else _num(ex_hist.get(r["date"], {}).get(key))
            pts.append([r["date"], v])
        for d, e in ex_hist.items():  # ימים שיש בהם רק נתונים נוספים
            if not any(p[0] == d for p in pts) and key not in (rows[0] if rows else {}):
                pts.append([d, _num(e.get(key))])
        pts.sort()
        series[key] = [p for p in pts if p[1] is not None]

    last = rows[-1] if rows else {}
    # יעד המיליון: כל המקורות שאישר רם 1.1.2027 (window28.GOAL_KEYS). הגרף היומי – ביקש רם 30.12.2026
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({**old, "extra_hist": ex_hist}, ensure_ascii=False, indent=0), encoding="utf-8")  # כדי ש-window28 יראה את הנתונים של היום
    import window28
    goal_daily = window28.goal_daily()
    goal_views = goal_daily[-1][1] if goal_daily else 0
    data = {
        "updated": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_date": last.get("date", ""),
        "goal": {"name": "יעד המיליון", "value": goal_views, "target": 1_000_000,
                 "note": "חשיפות בחודש האחרון: יוטיוב, פייסבוק, אינסטגרם, Threads, הורדות הפודקאסט ופינטרסט. טלגרם לא נכלל, כי הוא מוסר רק צפיות לכל פוסט.",
                 "daily": goal_daily,
                 "milestones": [["סוף מרץ 2027", "2027-03-31", 100_000], ["סוף יוני 2027", "2027-06-30", 300_000], ["סוף דצמבר 2027", "2027-12-31", 1_000_000]]},
        "metrics": [{"name": n, "key": k, "group": g} for n, k, g in METRICS],
        "series": series,
        "status": status if status is not None else old.get("status", {}),
        "not_measured": ["מכירות בוקפוד ופוראוור, ספוטיפיי, פינטרסט, טיקטוק, X ולינקדאין – מתעדכנים פעם בשבוע (מחוונים עם 📅)"],
        "extra_hist": ex_hist,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    print("לוח המחוונים עודכן:", OUT)


if __name__ == "__main__":
    write()


def _steps():
    base = 1
    while base < 10**9:
        for s in (1, 2.5, 5):
            yield s * base * 10
        base *= 10


def milestones():
    """מחוונים מצטברים (עוקבים, מנויים, צפיות סך הכול) שעברו יעד עגול מהמדידה הקודמת לאחרונה."""
    if not OUT.exists():
        return []
    d = json.loads(OUT.read_text(encoding="utf-8"))
    names = {m["key"]: m["name"] for m in d.get("metrics", []) if m["group"] == "רשתות" or m["key"] == "yt_views_total"}
    wins = []
    for k, n in names.items():
        pts = d.get("series", {}).get(k, [])
        if len(pts) < 2:
            continue
        before, now = pts[-2][1], pts[-1][1]
        hit = [m for m in _steps() if before < m <= now]
        if hit:
            wins.append(f"{n}: עברת את {int(max(hit)):,} (עכשיו {int(now):,})")
    return wins
