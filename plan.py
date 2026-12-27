"""התוכנית היומית של כל הנכסים (ביקש רם 16.12.2026): בכל נכס, פעם ביום – תוכן אחד של חדשות טובות + תוכן אחד מהיצירות.
הכול דרך החיבורים שכבר קיימים ב-GitHub, בלי חיבורים חדשים, כדי לא להעמיס פניות על הרשתות.

בוקר  – goodnews.py: חדשה טובה אחת לפייסבוק, אינסטגרם, Threads, טלגרם, יוטיוב (סרטון קצר), והאתר (docs/goodnews + פין לפינטרסט).
ערב   – יצירה אחת:
        ימי כרטיס (CARD_DAYS): content_post.py – ספר / אפליקציה / הרצאה / מוצר, לפי סבב נושאים. יוטיוב מקבל קטע מספר שמע.
        שאר הימים: post.py – קטע אחד מספר שמע, לכל הרשתות.
        רביעי: בטלגרם וב-Threads היצירה של היום היא השאלה השבועית (weekly_qa.py), ולכן הכרטיס לא עולה שם.
קטע מוכן מראש – clips_post.py: קטע אחד ביום מ-clips/ לפייסבוק, אינסטגרם ויוטיוב, נוסף על היצירה (אישר רם 19.12.2026: 20 קטעים מ"החותם האנושי").
בלוסקיי (באנגלית, The Daughters of Dinah) – ציטוט אחד ביום, בלי חדשות.
"""
import datetime
from zoneinfo import ZoneInfo

CARD_DAYS = (0, 2, 4, 6)  # 0=שני, 2=רביעי, 4=שישי, 6=ראשון
QA_DAY = 2                # רביעי
# שבוע ההשקה של "מה הקשר בין חשבון לבריאות?" (אישר רם 25.12.2026): כרטיס יצירה בכל יום, עם פוסט מהספר.
LAUNCH = ("2026-12-27", "2027-01-04")


def now():
    return datetime.datetime.now(ZoneInfo("Asia/Jerusalem"))


def today():
    return now().date().isoformat()


def launch_day():
    return LAUNCH[0] <= today() <= LAUNCH[1]


def pinned_today():
    """האם יש היום פוסט שנקבע לתאריך (תוכנית ינואר 2027, אישר רם 27.12.2026) – אז כרטיס היצירה רץ גם ביום שאינו יום כרטיס."""
    import json
    from pathlib import Path
    t = today()
    q = json.loads((Path(__file__).parent / "content_queue.json").read_text(encoding="utf-8"))
    return any(p.get("pin") and p.get("from", "0000") <= t <= p.get("until", "9999") for p in q)


def card_day():
    return now().weekday() in CARD_DAYS or launch_day() or pinned_today()


def log(state, kind, title, ok=(), bad=()):
    """יומן פרסומים מסודר ב-state.json (30 הימים האחרונים): מה עלה, לאן, ומה לא עלה. מופיע בדוח הבוקר."""
    days = state.setdefault("daily_log", {})
    d = days.setdefault(today(), {}).setdefault(kind, {"title": title, "ok": [], "bad": []})
    d["title"] = title
    d["ok"] = sorted(set(d["ok"]) | set(ok))
    d["bad"] = sorted((set(d["bad"]) | set(bad)) - set(d["ok"]))
    for k in sorted(days)[:-30]:
        del days[k]


NAMES = {"facebook": "פייסבוק", "instagram": "אינסטגרם", "threads": "Threads", "telegram": "טלגרם", "youtube": "יוטיוב", "site": "האתר"}


def report_lines(state):
    """שורות לדוח הבוקר: מה פורסם אתמול."""
    y = (now().date() - datetime.timedelta(days=1)).isoformat()
    d = state.get("daily_log", {}).get(y, {})
    out = []
    for kind, label in (("goodnews", "☀️ חדשה טובה"), ("creation", "🎨 יצירה"), ("creation_youtube", "🎨 יצירה ביוטיוב"), ("clip", "🎬 קטע מוכן מראש")):
        if kind in d:
            x = d[kind]
            out.append(f"• {label}: {x['title']} – " + ", ".join(NAMES.get(n, n) for n in x["ok"])
                       + (" | לא עלה ב: " + ", ".join(NAMES.get(n, n) for n in x["bad"]) if x["bad"] else " ✅"))
    return ["", "<b>🗓 מה פורסם אתמול</b>"] + out if out else []
