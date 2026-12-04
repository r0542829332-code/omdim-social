"""פעם בשבוע: שאלה ותשובה מאחד הפרקים (מהסיכומים של Gemini) - לערוץ הטלגרם ול-Threads.
- טלגרם: דרך הבוט הרשמי (TELEGRAM_BOT_TOKEN), רק בערוץ של רם.
- Threads: דרך ה-API הרשמי של Meta (THREADS_TOKEN), רק בחשבון של רם. עד 500 תווים לפוסט.
- שומר ב-state.json (weekly_qa) מה פורסם, כדי לא לחזור על אותה שאלה.
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error
from pathlib import Path
import post, transcribe

HOME = "https://r0542829332-code.github.io/omdim-social/"
TG = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TH = os.environ.get("THREADS_TOKEN", "").strip()
OUT = Path(__file__).parent / "docs" / "transcripts"


def req(url, params):
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(url, data=data, timeout=60) as r:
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


def main():
    state = post.load_state()
    key, it, f = pick(state)
    if not key:
        print("אין שאלה חדשה השבוע"); return
    page = f"{HOME}transcripts/{it['guid']}.html"
    ok = False
    if TG:
        text = (f"❓ <b>{f['q']}</b>\n\n{f['a']}\n\n🎧 מתוך \"{it['title']}\" – ספר השמע עומדים על הרגליים\n{page}\n\n"
                "#עומדים_על_הרגליים #שיווי_משקל")
        r = req(f"https://api.telegram.org/bot{TG}/sendMessage", {"chat_id": "@omdim_al_haraglayim", "text": text, "parse_mode": "HTML"})
        print("טלגרם:", "פורסם" if r.get("ok") else r); ok |= bool(r.get("ok"))
    if TH:
        tail = f"\n\n🎧 מתוך ספר השמע \"עומדים על הרגליים\"\n{page}"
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
        post.save_state(state)
    else:
        sys.exit("לא פורסם בשום מקום")


if __name__ == "__main__":
    main()
