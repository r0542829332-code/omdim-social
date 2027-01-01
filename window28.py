"""סקירת הנכסים לפי 28 יום (ביקש רם 1.1.2027): בכל ערוץ – מה קרה ב-28 הימים האחרונים, ולידו 28 הימים שלפניהם.

לא סופרים "מאז ומעולם". שלושה סוגי מדדים:
  1. מדדי תנועה (צפיות, חשיפה, מבקרים, הורדות): הערך של 28 הימים האחרונים. את 28 הימים הקודמים
     קוראים מה-API עצמו (עמודות *_prev28 שאוסף stats.py), ואם אין – מהערך שנרשם לפני 28 יום.
  2. עוקבים ומנויים: כמה נוספו ב-28 הימים האחרונים (היום פחות לפני 28 יום), מול כמה נוספו ב-28 שלפני.
  3. תוכן שפורסם: כמה פרקים/סרטונים/פוסטים חדשים עלו ב-28 הימים, מול 28 שלפני.

המקורות: stats/history.csv, docs/dashboard/data.json (extra_hist) ו-docs/dashboard/weekly.json. בלי פניות לשירותים.
"""
import csv, datetime, json
from pathlib import Path

ROOT = Path(__file__).parent

# (שם, מפתח 28 יום, מפתח 28 הקודמים או None)
FLOW = [
    ("צפיות ביוטיוב", "yt_views_28d", "yt_views_prev28"),
    ("דקות צפייה ביוטיוב", "yt_minutes_28d", "yt_minutes_prev28"),
    ("צפיות בפייסבוק", "fb_post_impressions_28d", "fb_impressions_prev28"),
    ("צפיות באינסטגרם", "ig_views_28d", "ig_views_prev28"),
    ("חשיפה באינסטגרם (אנשים)", "ig_reach_28d", "ig_reach_prev28"),
    ("הורדות הפודקאסט (אפל, אמזון ועוד; 30 יום)", "podcast_downloads_30d", None),
    ("מבקרים באתר ובבלוגים", "site_visitors_28d", "site_visitors_prev28"),
    ("צפיות ב-Threads", "th_views_28d", None),                      # נקרא מ-1.1.2027 (אישר רם)
    ("צפיות בפינטרסט (חודשי, נקרא פעם בשבוע)", "pinterest_monthly_views", None),
]
# מה נספר ביעד המיליון (אישר רם 1.1.2027): חשיפות 28 יום ביוטיוב, פייסבוק, אינסטגרם ו-Threads,
# הורדות הפודקאסט ב-30 יום וצפיות חודשיות בפינטרסט. טלגרם לא נכלל: טלגרם מוסר רק צפיות לכל פוסט, לא סך חודשי.
GOAL_KEYS = ("yt_views_28d", "fb_post_impressions_28d", "ig_views_28d", "th_views_28d", "podcast_downloads_30d", "pinterest_monthly_views")
GOAL_BASE = ("yt_views_28d", "fb_post_impressions_28d", "ig_views_28d")  # יום נספר רק כשיש לפחות את שלושת אלה
SLACK = {"pinterest_monthly_views": 7}
# (שם, מפתח מצטבר) – נספר רק מה שנוסף בתקופה
GROW = [
    ("מנויים חדשים ביוטיוב (נטו)", "yt_subscribers"),
    ("עוקבים חדשים בפייסבוק", "fb_followers"),
    ("עוקבים חדשים באינסטגרם", "ig_followers"),
    ("מנויים חדשים בערוץ הטלגרם", "tg_members"),
    ("עוקבים חדשים ב-Threads", "th_followers"),
    ("עוקבים חדשים בבלוסקיי", "bsky_followers"),
    ("עוקבים חדשים בפינטרסט", "pinterest_followers"),
]
CONTENT = [
    ("פרקים חדשים בפודקאסט", "feed_episodes"),
    ("סרטונים חדשים ביוטיוב", "yt_videos"),
    ("פוסטים חדשים באינסטגרם", "ig_posts"),
    ("פוסטים חדשים בבלוגים", ("blog_omdim", "blog_zchut")),
    ("פוסטים חדשים בבלוסקיי", "bsky_posts"),
]
# מדדים שהמדידה שלהם התחילה באמצע: אין השוואה עד ש-28 הימים הקודמים נמדדו כולם (אחרת "עלייה" מדומה)
MEASURE_START = {"site_visitors_28d": datetime.date(2026, 12, 7), "podcast_downloads_30d": datetime.date(2026, 12, 7)}
NO_DATA = "ספוטיפיי (לא מאפשר לקרוא האזנות מבחוץ), מכירות בוקפוד ופוראוור, טיקטוק, לינקדאין ו-X (נקראים ביד, לא כל יום)"


def _num(v):
    if v in ("", None) or str(v).endswith("+"):
        return None
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def load():
    """מחזיר מילון תאריך → {מפתח: מספר} מכל המקורות."""
    data = {}
    p = ROOT / "stats" / "history.csv"
    if p.exists():
        for r in csv.DictReader(p.open(encoding="utf-8")):
            data.setdefault(r["date"], {}).update({k: _num(v) for k, v in r.items() if k not in ("date", "errors")})
    p = ROOT / "docs" / "dashboard" / "data.json"
    if p.exists():
        for d, e in (json.loads(p.read_text(encoding="utf-8")).get("extra_hist") or {}).items():
            row = data.setdefault(d, {})
            for k, v in e.items():
                if row.get(k) is None:
                    row[k] = _num(v)
    p = ROOT / "docs" / "dashboard" / "weekly.json"
    if p.exists():
        for k, pts in (json.loads(p.read_text(encoding="utf-8")).get("series") or {}).items():
            for d, v in pts:
                data.setdefault(d, {}).setdefault(k, _num(v))
    return data


def _at(data, key, day, slack=3):
    """הערך של המפתח ביום מסוים, או ביום הקרוב לפניו (עד slack ימים)."""
    for i in range(slack + 1):
        v = data.get((day - datetime.timedelta(days=i)).isoformat(), {}).get(key)
        if v is not None:
            return v
    return None


def _val(data, key, day, slack=3):
    if isinstance(key, tuple):
        vs = [_at(data, k, day, slack) for k in key]
        return None if any(v is None for v in vs) else sum(vs)
    return _at(data, key, day, slack)


def _latest_day(data, key):
    """היום האחרון שבו יש ערך למפתח (לנתונים שנקראים פעם בשבוע)."""
    for d in sorted(data, reverse=True):
        if _val(data, key, datetime.date.fromisoformat(d), 0) is not None:
            return datetime.date.fromisoformat(d)
    return None


def rows(ref=None):
    """רשימת שורות: {group, name, now, prev}. now/prev=None כשאין נתונים."""
    data = load()
    ref = ref or (datetime.date.fromisoformat(max(data)) if data else datetime.date.today())
    d28, d56 = datetime.timedelta(days=28), datetime.timedelta(days=56)
    out = []
    for name, k, kp in FLOW:
        sl = SLACK.get(k, 2)
        now = _val(data, k, ref, sl)
        prev = _val(data, kp, ref, 2) if kp else None
        if prev is None:  # הערך המתגלגל שנרשם לפני 28 יום = בדיוק 28 הימים הקודמים
            prev = _val(data, k, ref - d28, sl)
        if k in MEASURE_START and ref - datetime.timedelta(days=58) < MEASURE_START[k]:
            prev = None
        out.append({"group": "תנועה", "name": name, "now": now, "prev": prev})
    for group, items in (("צמיחה", GROW), ("תוכן", CONTENT)):
        for name, k in items:
            slack = 7 if k == "pinterest_followers" else 3
            day = ref if slack == 3 else (_latest_day(data, k) or ref)
            a, b, c = _val(data, k, day, slack), _val(data, k, day - d28, slack), _val(data, k, day - d56, slack)
            since = None
            if a is not None and b is None:  # המדידה התחילה באמצע התקופה: סופרים מהיום הראשון שנמדד
                for i in range(27, 6, -1):
                    d0 = day - datetime.timedelta(days=i)
                    b = _val(data, k, d0, 0)
                    if b is not None:
                        since = d0
                        break
            now = None if a is None or b is None else a - b
            prev = None if since or b is None or c is None else b - c
            out.append({"group": group, "name": name, "now": now, "prev": prev, "since": since})
    return ref, out


def weeks(key, n=4, ref=None):
    """כמה נוסף בכל אחד מ-n השבועות האחרונים (מהישן לחדש), למדד מצטבר. None = חסר נתון."""
    data = load()
    ref = ref or datetime.date.fromisoformat(max(data))
    vals = [_val(data, key, ref - datetime.timedelta(days=7 * i)) for i in range(n, -1, -1)]
    return [None if a is None or b is None else b - a for a, b in zip(vals, vals[1:])]


def weeks_rolling(key, n=4, ref=None):
    """למדד של 7 ימים (למשל yt_views_7d): הערך בסוף כל שבוע, מהישן לחדש."""
    data = load()
    ref = ref or datetime.date.fromisoformat(max(data))
    return [_val(data, key, ref - datetime.timedelta(days=7 * i)) for i in range(n - 1, -1, -1)]


def fmt(v):
    if v is None:
        return "—"
    return f"{v:+,.0f}" if v < 0 else f"{v:,.0f}"


def trend(now, prev):
    if now is None:
        return "אין נתונים"
    if prev is None:
        return "אין עדיין השוואה"
    if prev == 0:
        return "⬆️ עלייה" if now > 0 else "➡️ ללא שינוי"
    g = (now - prev) / abs(prev) * 100
    if g >= 5:
        return f"⬆️ {g:+.0f}%"
    if g <= -5:
        return f"⬇️ {g:+.0f}%"
    return f"➡️ {g:+.0f}%"


def lines(html=True, with_missing=True):
    """שורות טקסט לדוח (טלגרם/Word/Markdown)."""
    b = (lambda s: f"<b>{s}</b>") if html else (lambda s: s)
    ref, rs = rows()
    start = ref - datetime.timedelta(days=27)
    out = [b(f"📊 סקירת הנכסים – 28 הימים האחרונים ({start.day}.{start.month}–{ref.day}.{ref.month}) מול 28 הימים שלפניהם")]
    titles = {"תנועה": "👀 צפיות, חשיפה והורדות", "צמיחה": "👥 עוקבים ומנויים שנוספו", "תוכן": "📝 תוכן שפורסם"}
    for g in ("תנועה", "צמיחה", "תוכן"):
        out.append(b(titles[g]))
        for r in (x for x in rs if x["group"] == g):
            if r["now"] is None:
                continue
            since = f" מאז {r['since'].day}.{r['since'].month}" if r.get("since") else ""
            cmp = "אין עדיין השוואה" if r["prev"] is None else f"לפני כן {fmt(r['prev'])}, {trend(r['now'], r['prev'])}"
            out.append(f"• {r['name']}: {fmt(r['now'])}{since} ({cmp})")
    missing = [r["name"] for r in rs if r["now"] is None]
    if with_missing:
        note = "28 הימים הקודמים נאספים מאז תחילת המדידה (29.11.2026), ולכן חלק מההשוואות יתמלאו בהדרגה."
        out += [note, "אין נתונים כרגע: " + ", ".join(missing + [NO_DATA])]
    return out


def goal_on(data, day):
    """סך החשיפות ליעד המיליון ביום מסוים, או None אם חסר אחד ממקורות הבסיס."""
    if any(_val(data, k, day, 0) is None for k in GOAL_BASE):
        return None
    return sum(_val(data, k, day, SLACK.get(k, 2)) or 0 for k in GOAL_KEYS)


def goal_daily(days=120):
    """[[תאריך, סך חשיפות]] לכל יום שיש בו נתוני בסיס – לגרף היומי בלוח המחוונים."""
    data = load()
    out = []
    for d in sorted(data)[-days:]:
        v = goal_on(data, datetime.date.fromisoformat(d))
        if v is not None:
            out.append([d, v])
    return out


def total_views():
    """חשיפות ליעד המיליון לפי GOAL_KEYS (אישר רם 1.1.2027). מחזיר (עכשיו, 28 הקודמים)."""
    data = load()
    pts = goal_daily()
    if not pts:
        return 0, None
    ref = datetime.date.fromisoformat(pts[-1][0])
    before = goal_on(data, ref - datetime.timedelta(days=28))
    return pts[-1][1], before


if __name__ == "__main__":
    print("\n".join(lines(html=False)))
    print("יוטיוב – צפיות שנוספו בכל שבוע:", weeks("yt_views_total"))
