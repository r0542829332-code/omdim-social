"""יומן מדדים ופעולות – תיעוד יומי של כל הנכסים (ביקש רם 23.12.2026: "מעדיף כל יום לתעד").

כל בוקר, אחרי איסוף הנתונים, נרשם היום של אתמול ב-stats/journal.json:
  1. המדדים של אותו יום (מתוך stats/history.csv) והשינוי מהיום הקודם.
  2. מה פורסם ואיפה (היומן של state.json), ומה לא עלה.
  3. השינויים שנעשו ביד באתר ובבוטים באותו יום (היסטוריית השינויים, בלי ריצות אוטומטיות).
מהרשומות נבנה stats/journal.md (לקריאה ב-GitHub). ביום ראשון נשלח לרם בטלגרם קובץ Word מלא של כל היומן.

  python journal.py            - רושם את אתמול (וימים שחסרים), בונה את journal.md, ובראשון שולח את קובץ ה-Word
  python journal.py backfill   - רושם את כל הימים מאז תחילת המדידה (פעם אחת)
  python journal.py docx       - רק בונה את קובץ ה-Word (out/) בלי לשלוח
"""
import csv, datetime, json, os, subprocess, sys, urllib.request, uuid
from pathlib import Path
from zoneinfo import ZoneInfo

import polite

ROOT = Path(__file__).parent
HIST = ROOT / "stats" / "history.csv"
SHEET = ROOT / "stats" / "sheet.csv"
J = ROOT / "stats" / "journal.json"
MD = ROOT / "stats" / "journal.md"
OUT = ROOT / "out"
BOTS = ("social-bot", "feed-bot", "github-actions[bot]")
NETS = {"facebook": "פייסבוק", "instagram": "אינסטגרם", "threads": "Threads", "telegram": "טלגרם", "youtube": "יוטיוב",
        "site": "האתר", "bluesky": "Bluesky", "pinterest": "פינטרסט"}
KINDS = {"goodnews": "חדשה טובה", "creation": "יצירה", "creation_youtube": "יצירה ביוטיוב", "clip": "קטע קצר"}
# המדדים שנכנסים ליומן: מפתח ב-history.csv → שם בעברית
METRICS = [("fb_followers", "עוקבים בפייסבוק"), ("fb_post_impressions_28d", "חשיפות בפייסבוק (28 יום)"),
           ("ig_followers", "עוקבים באינסטגרם"), ("ig_reach_28d", "חשיפה באינסטגרם (28 יום)"),
           ("yt_subscribers", "מנויים ביוטיוב"), ("yt_views_total", "צפיות ביוטיוב (סך הכול)"),
           ("yt_views_28d", "צפיות ביוטיוב (28 יום)"), ("yt_minutes_28d", "דקות צפייה ביוטיוב (28 יום)"),
           ("feed_episodes", "פרקים בפודקאסט"), ("fb_posts_7d", "פוסטים בפייסבוק (7 ימים)")]


def israel_today():
    return datetime.datetime.now(ZoneInfo("Asia/Jerusalem")).date()


def num(v):
    try:
        return float(str(v).replace(",", "").replace("+", ""))
    except Exception:
        return None


def fmt(v):
    n = num(v)
    if n is None:
        return ""
    return f"{int(n):,}" if n == int(n) else f"{n:,.1f}"


def history():
    return {r["date"]: r for r in csv.DictReader(HIST.open(encoding="utf-8"))} if HIST.exists() else {}


def commits(day):
    """שינויים שנעשו ביד באותו יום (שעון ישראל), בלי ריצות הבוטים."""
    start = datetime.datetime.combine(day, datetime.time(), ZoneInfo("Asia/Jerusalem"))
    end = start + datetime.timedelta(days=1)
    try:
        out = subprocess.run(["git", "log", f"--since={start.isoformat()}", f"--until={end.isoformat()}",
                              "--format=%an\t%s"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except Exception as e:
        print("קריאת ההיסטוריה נכשלה:", e)
        return []
    rows = [l.split("\t", 1) for l in out.splitlines() if "\t" in l]
    subj = [s for a, s in rows if a not in BOTS and s not in ("מתזמן",)]
    return list(reversed(subj))  # מהמוקדם למאוחר


def posts(day, state):
    out = []
    for kind, x in (state.get("daily_log", {}).get(day.isoformat(), {}) or {}).items():
        out.append({"kind": KINDS.get(kind, kind), "title": x.get("title", ""),
                    "ok": [NETS.get(n, n) for n in x.get("ok", [])], "bad": [NETS.get(n, n) for n in x.get("bad", [])]})
    return out


def entry(day, hist, state, old=None):
    d = day.isoformat()
    row, prev = hist.get(d), hist.get((day - datetime.timedelta(days=1)).isoformat())
    m = []
    for k, name in METRICS:
        v = num(row.get(k)) if row else None
        if v is None:
            continue
        p = num(prev.get(k)) if prev else None
        m.append({"name": name, "value": fmt(v), "change": (None if p is None else v - p)})
    e = {"date": d, "metrics": m, "posts": posts(day, state), "changes": commits(day)}
    if old:  # רשומה קיימת: לא מוחקים פרסומים שכבר נרשמו (היומן ב-state.json נשמר רק 30 יום)
        if not e["posts"]:
            e["posts"] = old.get("posts", [])
        if not e["changes"]:
            e["changes"] = old.get("changes", [])
        if not e["metrics"]:
            e["metrics"] = old.get("metrics", [])
    return e


def load():
    return json.loads(J.read_text(encoding="utf-8")) if J.exists() else {}


def save(j):
    J.write_text(json.dumps(dict(sorted(j.items())), ensure_ascii=False, indent=1), encoding="utf-8")


def heb(d):
    y, m, dd = d.split("-")
    return f"{int(dd)}.{int(m)}.{y}"


def change_txt(c):
    if not c:
        return ""
    return f" ({'+' if c > 0 else '−'}{fmt(abs(c))})"


def render_md(j):
    out = ["# יומן מדדים ופעולות – הנכסים של רם", "",
           "נרשם אוטומטית כל יום: המדדים, מה פורסם ואיפה, והשינויים שנעשו באתר ובבוטים. מהחדש לישן.", ""]
    for d in sorted(j, reverse=True):
        e = j[d]
        out.append(f"## {heb(d)}")
        if e["metrics"]:
            out.append("**מדדים:** " + " · ".join(f"{m['name']} {m['value']}{change_txt(m['change'])}" for m in e["metrics"]))
        for p in e["posts"]:
            line = f"- **{p['kind']}:** {p['title']} – " + (", ".join(p["ok"]) or "לא עלה")
            if p["bad"]:
                line += " | לא עלה ב: " + ", ".join(p["bad"])
            out.append(line)
        for c in e["changes"]:
            out.append(f"- **שינוי:** {c}")
        if not (e["posts"] or e["changes"]):
            out.append("- לא נרשמו פרסומים או שינויים ביום הזה.")
        out.append("")
    MD.write_text("\n".join(out), encoding="utf-8")


def build_docx(j, path):
    """קובץ Word מימין לשמאל: כל ימי היומן, ובסוף טבלת המדדים היומיים המלאה."""
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt

    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Arial", Pt(11)
    st.element.rPr.rFonts.set(qn("w:cs"), "Arial")

    def rtl(p):
        p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
        return p

    def run(p, text, bold=False, size=None):
        r = p.add_run(text)
        r.bold = bold
        if size:
            r.font.size = Pt(size)
        r._r.get_or_add_rPr().append(OxmlElement("w:rtl"))

    def para(text="", style=None, bold_lead=None):
        p = rtl(doc.add_paragraph(style=style) if style else doc.add_paragraph())
        if bold_lead:
            run(p, bold_lead, True)
        run(p, text)
        return p

    def heading(text, level):
        run(rtl(doc.add_heading(level=level)), text)

    heading("יומן מדדים ופעולות – הנכסים של רם", 0)
    para(f"נכון ל־{heb(max(j))}. נרשם אוטומטית כל יום: המדדים, מה פורסם ואיפה, והשינויים שנעשו באתר ובבוטים.")
    para("הימים מסודרים מהחדש לישן. בסוף הקובץ יש טבלה של כל המדדים היומיים.")
    # סקירת הנכסים לפי 28 יום מול 28 הימים שלפניהם (ביקש רם 1.1.2027) – בראש הקובץ; היומן היומי נשאר כמו שהוא
    try:
        import window28
        for ln in window28.lines(html=False):
            if ln.startswith("•"):
                para(ln[1:].strip(), "List Bullet")
            elif ln[:1] in "📊👀👥📝":
                heading(ln, 1 if ln.startswith("📊") else 2)
            else:
                para(ln)
    except Exception as e:
        print("סקירת 28 יום:", e)
    for d in sorted(j, reverse=True):
        e = j[d]
        heading(heb(d), 2)
        if e["metrics"]:
            para(" · ".join(f"{m['name']} {m['value']}{change_txt(m['change'])}" for m in e["metrics"]), bold_lead="מדדים: ")
        for p in e["posts"]:
            t = f"{p['title']} – " + (", ".join(p["ok"]) or "לא עלה") + (" | לא עלה ב: " + ", ".join(p["bad"]) if p["bad"] else "")
            para(t, "List Bullet", bold_lead=f"{p['kind']}: ")
        for c in e["changes"]:
            para(c, "List Bullet", bold_lead="שינוי: ")
        if not (e["posts"] or e["changes"]):
            para("לא נרשמו פרסומים או שינויים ביום הזה.")

    if SHEET.exists():
        sec = doc.add_section()
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = sec.page_height, sec.page_width
        sec.left_margin = sec.right_margin = Cm(1.5)
        heading("המדדים היומיים המלאים", 1)
        para("משבצת ריקה פירושה שהמדד עוד לא נאסף באותו יום.")
        rows = list(csv.reader(SHEET.open(encoding="utf-8")))
        head, data = rows[0], rows[1:]
        for r in data:
            r[0] = heb(r[0]) if r and r[0].count("-") == 2 else r[0]
        for title, g in (("פייסבוק ואינסטגרם", [0, 1, 2, 3, 4, 5, 6, 7, 14]), ("יוטיוב והפודקאסט", [0, 8, 9, 10, 15, 16, 17, 11, 12, 13])):
            g = [k for k in g if k < len(head)]
            heading(title, 2)
            t = doc.add_table(rows=len(data) + 1, cols=len(g))
            t.style = "Table Grid"
            t._tbl.tblPr.append(OxmlElement("w:bidiVisual"))
            for i, r in enumerate([head] + data):
                for jx, k in enumerate(g):
                    p = rtl(t.cell(i, jx).paragraphs[0])
                    run(p, r[k] if k < len(r) else "", bold=(i == 0), size=8)
    doc.save(path)
    return path


def report_chat():
    state = json.loads((ROOT / "state.json").read_text(encoding="utf-8")) if (ROOT / "state.json").exists() else {}
    chat = state.get("report_chat")
    if not chat:
        try:
            import challenge
            chat = challenge.load().get("report_chat")
        except Exception as e:
            print("קריאת מזהה הצ'אט נכשלה:", e)
    return chat


def send_docx(path, caption):
    """שולח לרם את קובץ ה-Word בבוט הטלגרם (אותו צ'אט של דוח הבוקר). פנייה אחת, בלי שליחה כפולה."""
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), report_chat()
    if not (tok and chat):
        print("אין טוקן או צ'אט – לא נשלח")
        return False
    b = uuid.uuid4().hex
    body = b"".join([
        f"--{b}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat}\r\n".encode(),
        f"--{b}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{caption}\r\n".encode(),
        f"--{b}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"journal.docx\"\r\n"
        "Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document\r\n\r\n".encode(),
        path.read_bytes(), f"\r\n--{b}--\r\n".encode()])
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendDocument", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    try:
        with polite.urlopen(req, timeout=60) as r:
            ok = json.loads(r.read()).get("ok")
        print("נשלח בטלגרם" if ok else "שליחה נכשלה")
        return bool(ok)
    except Exception as e:
        print("שליחה לטלגרם נכשלה:", str(e)[:150])
        return False


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "daily"
    hist = history()
    state = json.loads((ROOT / "state.json").read_text(encoding="utf-8")) if (ROOT / "state.json").exists() else {}
    j = load()
    yesterday = israel_today() - datetime.timedelta(days=1)
    if mode == "backfill" or not j:
        start = min(datetime.date.fromisoformat(d) for d in hist) if hist else yesterday
    else:  # אתמול, וגם ימים שהוחמצו (עד שבוע אחורה)
        start = max(yesterday - datetime.timedelta(days=6), datetime.date.fromisoformat(max(j)))
    day = start
    while day <= yesterday:
        j[day.isoformat()] = entry(day, hist, state, j.get(day.isoformat()))
        day += datetime.timedelta(days=1)
    save(j)
    render_md(j)
    print("ימים ביומן:", len(j), "| עד:", max(j))
    if mode == "docx" or israel_today().weekday() == 6:  # ראשון: הקובץ המלא לרם
        OUT.mkdir(exist_ok=True)
        path = build_docx(j, OUT / "journal.docx")
        sent = ROOT / "stats" / "journal_sent.txt"  # מונע שליחה כפולה באותו יום
        if mode != "docx" and (not sent.exists() or sent.read_text().strip() != israel_today().isoformat()):
            if send_docx(path, f"📒 יומן המדדים והפעולות של הנכסים שלך, נכון ל־{heb(max(j))}"):
                sent.write_text(israel_today().isoformat())


if __name__ == "__main__":
    main()
