"""פרסום פרק אחד ביום לערוץ הטלגרם t.me/omdim_al_haraglayim דרך הבוט הרשמי (Bot API).
- רץ מתוך post.yml אחרי הפרסום בפייסבוק.
- מפרסם רק בערוץ של רם (הבוט מנהל עם הרשאת הודעות בלבד) - לפי תנאי השימוש של טלגרם.
- שומר ב-state.json (מפתח telegram) מה פורסם, כדי לא לפרסם פעמיים.
"""
import polite  # פניות מנומסות – ראו polite.py
import html, json, os, sys, urllib.error, urllib.request, urllib.parse
import post
import utm

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT = os.environ.get("TELEGRAM_CHAT", "@omdim_al_haraglayim").strip()
LINKS = "https://r0542829332-code.github.io/omdim-social/links/"
MAX = int(os.environ.get("TG_MAX_PER_RUN", "1"))


def tg(method, **params):
    data = urllib.parse.urlencode(params).encode()
    try:
        with polite.urlopen(f"https://api.telegram.org/bot{TOKEN}/{method}", data=data, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}") or {"ok": False, "code": e.code}


def threads_post(ep, link):
    """אותו פרק גם ב-Threads, דרך ה-API הרשמי של Meta (THREADS_TOKEN), רק בחשבון של רם. עד 500 תווים."""
    th = os.environ.get("THREADS_TOKEN", "").strip()
    if not th:
        return
    body = f"🎧 פרק חדש בספר השמע \"{post.book_name(ep['title'])}\"\n{post.strip_book(ep['title'])}\n\n▶️ {link}"
    def call(path, **p):
        try:
            with polite.urlopen(f"https://graph.threads.net/v1.0/me/{path}", data=urllib.parse.urlencode(p).encode(), timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return {"error": e.read().decode("utf-8", "ignore")[:200]}
    c = call("threads", media_type="TEXT", text=body[:500], access_token=th)
    if c.get("id"):
        import time; time.sleep(5)
        p = call("threads_publish", creation_id=c["id"], access_token=th)
        print("Threads:", "פורסם" if p.get("id") else p)
    else:
        print("Threads נכשל:", c)


def main():
    if not TOKEN:
        print("אין TELEGRAM_BOT_TOKEN - מדלג על טלגרם"); return
    me = tg("getMe")
    print("בוט:", me.get("result", {}).get("username") if me.get("ok") else me)
    state = post.load_state()
    done = set(state.get("telegram", []))
    todo = [e for e in post.read_feed() if e["guid"] not in done]
    zz = [e for e in todo if e["title"].startswith(post.ZCHUT)]; oo = [e for e in todo if not e["title"].startswith(post.ZCHUT)]
    if zz and oo:  # חלוקה שווה בין שני הספרים
        first, second = (zz, oo) if state.get("tg_last_book") != "zchut" else (oo, zz)
        todo = [x for pair in zip(first, second) for x in pair] + first[len(second):] + second[len(first):]
    todo = todo[:MAX]
    if not todo:
        print("אין פרקים חדשים לטלגרם"); return
    for ep in todo:
        link = ep["link"] or post.SHOW_URL
        desc = (ep.get("desc") or "").strip()
        if len(desc) > 600:
            desc = desc[:600].rsplit(" ", 1)[0] + "…"
        z = ep["title"].startswith(post.ZCHUT)
        tags = "#זכות_לא_בושה #סל_שיקום #בריאות_הנפש" if z else "#עומדים_על_הרגליים #ספר_שמע #שיווי_משקל"
        text = (f"🎧 <b>{html.escape(ep['title'])}</b>\n\n{html.escape(desc)}\n\n"
                f"▶️ להאזנה בספוטיפיי: {link}\n"
                + (f"📖 הספר המלא לקריאה חינם: {html.escape(utm.tag('https://r0542829332-code.github.io/omdim-social/zchut/', 'telegram', 'episode'))}\n" if z else "")
                + f"📚 הספרים וכל הקישורים: {html.escape(utm.tag(LINKS, 'telegram', 'episode'))}\n\n{tags}")
        r = tg("sendMessage", chat_id=CHAT, text=text, parse_mode="HTML")
        if not r.get("ok"):
            sys.exit(f"טלגרם נכשל: {r}")
        print("פורסם בטלגרם:", ep["title"])
        state["tg_last_book"] = "zchut" if ep["title"].startswith(post.ZCHUT) else "omdim"
        threads_post(ep, link)
        state.setdefault("telegram", []).append(ep["guid"])
        post.save_state(state)


if __name__ == "__main__":
    main()
