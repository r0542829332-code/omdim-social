"""פרסום פרק אחד ביום לערוץ הטלגרם t.me/omdim_al_haraglayim דרך הבוט הרשמי (Bot API).
- רץ מתוך post.yml אחרי הפרסום בפייסבוק.
- מפרסם רק בערוץ של רם (הבוט מנהל עם הרשאת הודעות בלבד) - לפי תנאי השימוש של טלגרם.
- שומר ב-state.json (מפתח telegram) מה פורסם, כדי לא לפרסם פעמיים.
"""
import html, json, os, sys, urllib.error, urllib.request, urllib.parse
import post

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT = os.environ.get("TELEGRAM_CHAT", "@omdim_al_haraglayim").strip()
LINKS = "https://r0542829332-code.github.io/omdim-social/links/"
MAX = int(os.environ.get("TG_MAX_PER_RUN", "1"))


def tg(method, **params):
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/{method}", data=data, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}") or {"ok": False, "code": e.code}


def main():
    if not TOKEN:
        print("אין TELEGRAM_BOT_TOKEN - מדלג על טלגרם"); return
    me = tg("getMe")
    print("בוט:", me.get("result", {}).get("username") if me.get("ok") else me)
    state = post.load_state()
    done = set(state.get("telegram", []))
    todo = [e for e in post.read_feed() if e["guid"] not in done][:MAX]
    if not todo:
        print("אין פרקים חדשים לטלגרם"); return
    for ep in todo:
        link = ep["link"] or post.SHOW_URL
        desc = (ep.get("desc") or "").strip()
        if len(desc) > 600:
            desc = desc[:600].rsplit(" ", 1)[0] + "…"
        text = (f"🎧 <b>{html.escape(ep['title'])}</b>\n\n{html.escape(desc)}\n\n"
                f"▶️ להאזנה בספוטיפיי: {link}\n"
                f"📚 הספרים וכל הקישורים: {LINKS}\n\n"
                "#עומדים_על_הרגליים #ספר_שמע #שיווי_משקל")
        r = tg("sendMessage", chat_id=CHAT, text=text, parse_mode="HTML")
        if not r.get("ok"):
            sys.exit(f"טלגרם נכשל: {r}")
        print("פורסם בטלגרם:", ep["title"])
        state.setdefault("telegram", []).append(ep["guid"])
        post.save_state(state)


if __name__ == "__main__":
    main()
