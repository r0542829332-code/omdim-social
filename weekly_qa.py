"""פעם בשבוע: שאלה ותשובה מאחד הפרקים (מהסיכומים של Gemini) - לערוץ הטלגרם ול-Threads.
- טלגרם: דרך הבוט הרשמי (TELEGRAM_BOT_TOKEN), רק בערוץ של רם.
- Threads: דרך ה-API הרשמי של Meta (THREADS_TOKEN), רק בחשבון של רם. עד 500 תווים לפוסט.
- שומר ב-state.json (weekly_qa) מה פורסם, כדי לא לחזור על אותה שאלה.
"""
import polite  # פניות מנומסות – ראו polite.py
import json, os, sys, urllib.parse, urllib.request, urllib.error
from pathlib import Path
import post, transcribe, utm
import html

HOME = "https://r0542829332-code.github.io/omdim-social/"
TG = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TH = os.environ.get("THREADS_TOKEN", "").strip()
OUT = Path(__file__).parent / "docs" / "transcripts"


def req(url, params):
    data = urllib.parse.urlencode(params).encode()
    try:
        with polite.urlopen(url, data=data, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode("utf-8", "ignore")[:300]}


def pick(state):
    used = set(state.get("weekly_qa", []))
    for it in transcribe.items():
        js = OUT / f"{it['guid']}.summary.json"
        if not js.exists():
            continue
        sm = json.loads(js.read_text(encoding="utf-8"))
        for i, f in enumerate(sm.get("faq", [])):
            key = f"{it['guid']}:{i}"
            if key not in used and f.get("q") and f.get("a"):
                return key, it, f
    return None, None, None


def check():
    """בדיקה בלבד, בלי לפרסם: האם המפתחות עובדים."""
    if TH:
        try:
            with polite.urlopen(f"https://graph.threads.net/v1.0/me?fields=username&access_token={TH}", timeout=30) as r:
                print("Threads: המפתח תקין, החשבון:", json.loads(r.read()).get("username"))
        except urllib.error.HTTPError as e:
            print("Threads: המפתח לא עובד:", e.read().decode("utf-8", "ignore")[:200])
    else:
        print("Threads: אין מפתח THREADS_TOKEN")
    if TG:
        with polite.urlopen(f"https://api.telegram.org/bot{TG}/getMe", timeout=30) as r:
            print("טלגרם: תקין" if json.loads(r.read()).get("ok") else "טלגרם: לא תקין")


def main():
    if os.environ.get("CHECK_ONLY"):
        return check()
    state = post.load_state()
    # לסירוגין: שבוע "עומדים על הרגליים" (שאלה ותשובה), שבוע "זכות, לא בושה" (צעד קטן להיום מתוך פרק)
    if state.get("weekly_qa_last") == "omdim" and zchut_week(state):
        return
    key, it, f = pick(state)
    if not key:
        print("אין שאלה חדשה השבוע")
        zchut_week(state); return
    page = f"{HOME}transcripts/{it['guid']}.html"
    ok = False
    if TG:
        text = (f"❓ <b>{f['q']}</b>\n\n{f['a']}\n\n🎧 מתוך \"{it['title']}\" – ספר השמע עומדים על הרגליים\n{page}\n\n"
                "#עומדים_על_הרגליים #שיווי_משקל").replace(page, html.escape(utm.tag(page, "telegram", "weekly_qa")))
        r = req(f"https://api.telegram.org/bot{TG}/sendMessage", {"chat_id": "@omdim_al_haraglayim", "text": text, "parse_mode": "HTML"})
        print("טלגרם:", "פורסם" if r.get("ok") else r); ok |= bool(r.get("ok"))
    if TH:
        tail = f"\n\n🎧 מתוך ספר השמע \"עומדים על הרגליים\"\n{utm.tag(page, 'threads', 'weekly_qa')}"
        body = f"❓ {f['q']}\n\n{f['a']}"
        text = (body[:500 - len(tail) - 1] + "…" if len(body) + len(tail) > 500 else body) + tail
        c = req("https://graph.threads.net/v1.0/me/threads", {"media_type": "TEXT", "text": text, "access_token": TH})
        if c.get("id"):
            import time; time.sleep(5)
            p = req("https://graph.threads.net/v1.0/me/threads_publish", {"creation_id": c["id"], "access_token": TH})
            print("Threads:", "פורסם" if p.get("id") else p); ok |= bool(p.get("id"))
        else:
            print("Threads נכשל:", c)
    if ok:
        state.setdefault("weekly_qa", []).append(key)
        state["weekly_qa_last"] = "omdim"
        post.save_state(state)
    else:
        sys.exit("לא פורסם בשום מקום")


def publish(tg_text, th_text):
    ok = False
    if TG:
        r = req(f"https://api.telegram.org/bot{TG}/sendMessage", {"chat_id": "@omdim_al_haraglayim", "text": tg_text, "parse_mode": "HTML"})
        print("טלגרם:", "פורסם" if r.get("ok") else r); ok |= bool(r.get("ok"))
    if TH:
        c = req("https://graph.threads.net/v1.0/me/threads", {"media_type": "TEXT", "text": th_text[:500], "access_token": TH})
        if c.get("id"):
            import time; time.sleep(5)
            p = req("https://graph.threads.net/v1.0/me/threads_publish", {"creation_id": c["id"], "access_token": TH})
            print("Threads:", "פורסם" if p.get("id") else p); ok |= bool(p.get("id"))
    return ok


def zchut_week(state):
    """"צעד קטן להיום" מפרק ב"זכות, לא בושה" שעוד לא פורסם. מחזיר True אם פורסם."""
    import re, html as h
    src = (Path(__file__).parent / "zchut" / "content.txt")
    if not src.exists():
        return False
    used = set(state.get("weekly_qa_zchut", []))
    title = None
    for line in src.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
        m = re.match(r">\s*צעד קטן להיום:?\s*(.+)", line)
        if m and title and title not in used and title.startswith("פרק"):
            step = m.group(1).strip()
            link = f"{HOME}zchut/"
            tg_text = (f"💡 <b>צעד קטן להיום</b> – מתוך \"זכות, לא בושה\"\n{h.escape(title)}\n\n{h.escape(step)}\n\n"
                       f"📖 הספר המלא לקריאה חינם: {h.escape(utm.tag(link, 'telegram', 'weekly_qa'))}\n\n#סל_שיקום #זכות_לא_בושה")
            th_text = f"💡 צעד קטן להיום – מתוך \"זכות, לא בושה\"\n{title}\n\n{step}\n\n📖 {utm.tag(link, 'threads', 'weekly_qa')}"
            if publish(tg_text, th_text):
                state.setdefault("weekly_qa_zchut", []).append(title)
                state["weekly_qa_last"] = "zchut"
                post.save_state(state)
                return True
            return False
    return False


if __name__ == "__main__":
    main()
