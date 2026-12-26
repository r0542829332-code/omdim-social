"""אתגר "21 יום על הרגליים" (ביקש רם 7.12.2026) – דרך הבוט בטלגרם, בחינם, ב-GitHub.

מי שלוחץ על הקישור t.me/omdim_ram_menashe_bot?start=challenge מצטרף, ומקבל כל יום הודעה אחת:
תרגיל קצר של היום מתוך מפגש בספר "עומדים על הרגליים" + קישור להאזנה. שליחת "עצור" או /stop – מפסיקה.
רם מקבל את דוח הבוקר דרך הקישור t.me/omdim_ram_menashe_bot?start=report (כך report.py לא מתבלבל עם משתתפי האתגר).

רשימת המשתתפים נשמרת מוצפנת (challenge/participants.enc) – מזהי טלגרם לא נחשפים במאגר הציבורי.
פעם בכמה שעות: קורא הודעות חדשות לבוט; פעם ביום לכל משתתף: שולח את היום הבא. בקצב רגוע, לפי כללי טלגרם לבוטים.
  python challenge.py        - ריצה רגילה
  python challenge.py site   - בונה את דף האתגר docs/challenge/index.html
"""
import polite  # פניות מנומסות – ראו polite.py
import livriut  # מערכת "לבריאות" – הודעה יומית ב-08:00 (23.12.2026)
import base64
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
BOT = "omdim_ram_menashe_bot"
JOIN = f"https://t.me/{BOT}?start=challenge"
SITE = "https://r0542829332-code.github.io/omdim-social/"
ENC = ROOT / "challenge" / "participants.enc"
DAYS = 21


def today():
    return (dt.datetime.utcnow() + dt.timedelta(hours=2)).date()


READ_ONLY = {"getUpdates", "getMe"}  # קריאה בלבד – בטוח לנסות שוב אחרי תקלת רשת


def tg(method, **p):
    import urllib.request
    req = urllib.request.Request(f"https://api.telegram.org/bot{TOKEN}/{method}", data=urllib.parse.urlencode(p).encode())
    try:
        with polite.urlopen(req, timeout=30, idempotent=method in READ_ONLY) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read() or b"{}")
        except ValueError:
            return {"ok": False, "error_code": e.code}
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        # תקלת רשת (למשל "Connection reset by peer" – כמו בריצה שנכשלה ב-21.12.2026).
        # לא מפילים את הריצה: מחזירים כישלון, והקוד שומר את מה שכבר נעשה וממשיך בריצה הבאה.
        print(f"תקלת רשת מול טלגרם ({method}): {e}")
        return {"ok": False, "network_error": True}


# ---------- תוכן 21 הימים: מפגשים 1-21 של הספר, מתוך הסיכומים בדפי התמלול ----------
def days():
    d = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
    items = d["items"] if isinstance(d, dict) else d
    by = {}
    for i in items:
        m = re.search(r"מפגש (\d+):\s*(.+)$", i["title"])
        if m and "זכות" not in i["title"] and int(m.group(1)) <= DAYS:
            by[int(m.group(1))] = (m.group(2).strip(), i["guid"])
    out = []
    for n in range(1, DAYS + 1):
        if n not in by:
            continue
        title, guid = by[n]
        sj = ROOT / "docs" / "transcripts" / f"{guid}.summary.json"
        s = json.loads(sj.read_text(encoding="utf-8")) if sj.exists() else {}
        summary = re.split(r"(?<=[.!?])\s", s.get("summary", "").strip())[0] if s.get("summary") else ""
        points = s.get("points", [])[:2]
        out.append({"n": n, "title": title, "summary": summary, "points": points,
                    "url": f"{SITE}transcripts/{guid}.html?utm_source=telegram&utm_medium=bot&utm_campaign=challenge21"})
    return out


def message(day):
    pts = "\n".join(f"• {html.escape(p, quote=False)}" for p in day["points"])
    return (f"🌱 <b>יום {day['n']} מתוך {DAYS} – {html.escape(day["title"], quote=False)}</b>\n\n"
            f"{html.escape(day["summary"], quote=False)}\n\n"
            f"<b>התרגיל של היום (כ-5 דקות):</b>\n{pts}\n\n"
            f"🎧 <a href=\"{day['url']}\">להאזנה למפגש המלא</a>\n\n"
            "הספר ממליץ לתרגל את המפגש המלא פעמיים בשבוע, עם יום מנוחה ביניהם; בשאר הימים – רק את התרגיל הקצר.\n"
            "<i>ליד כיסא יציב, בקצב שלכם. התרגול אינו מחליף ייעוץ רפואי.</i>")


# ---------- שמירה מוצפנת ----------
def _fernet():
    from cryptography.fernet import Fernet
    key = base64.urlsafe_b64encode(hashlib.sha256(("challenge:" + TOKEN).encode()).digest())
    return Fernet(key)


def load():
    if not ENC.exists():
        return {"people": {}, "offset": 0}
    return json.loads(_fernet().decrypt(ENC.read_bytes()))


def save(data):
    ENC.parent.mkdir(exist_ok=True)
    ENC.write_bytes(_fernet().encrypt(json.dumps(data).encode()))


# ---------- ריצה ----------
def run():
    if not TOKEN:
        sys.exit("חסר TELEGRAM_BOT_TOKEN")
    data = load()
    people = data["people"]
    all_days = days()

    u = tg("getUpdates", offset=data.get("offset", 0), allowed_updates='["message"]', timeout=0)
    if not (u or {}).get("ok"):
        print("קריאת הודעות נכשלה:", str(u)[:200])
        if "webhook" in str(u).lower():
            print("לבוט מוגדר webhook - מבטלים אותו כדי שאפשר יהיה לקרוא הודעות")
            print(tg("deleteWebhook"))
            u = tg("getUpdates", offset=data.get("offset", 0), allowed_updates='["message"]', timeout=0)
    print("הודעות חדשות לבוט:", len((u or {}).get("result", [])))
    reg = False
    joined = left = 0
    for upd in (u or {}).get("result", []):
        data["offset"] = upd["update_id"] + 1
        msg = upd.get("message") or {}
        chat = msg.get("chat", {})
        if chat.get("type") != "private":
            continue
        cid, text = str(chat["id"]), (msg.get("text") or "").strip()
        if text.startswith("/start report"):  # רם מבקש את דוח הבוקר
            data["report_chat"] = chat["id"]  # נשמר מוצפן, לא במאגר הגלוי
            reg = True
            tg("sendMessage", chat_id=cid, text="✅ מעכשיו דוח הבוקר יגיע לכאן כל יום.")
        elif livriut.handle(data, tg, cid, text):  # הרשמה/ביטול/תוכן של "לבריאות" – לא נוגע באתגר
            pass
        elif text.startswith("/start"):
            if cid not in people:
                people[cid] = {"start": today().isoformat(), "sent": 0, "last": ""}
                joined += 1
                tg("sendMessage", chat_id=cid, parse_mode="HTML",
                   text=("ברוכים הבאים לאתגר <b>21 יום על הרגליים</b> 🌿\n"
                         "כל יום תקבלו כאן הודעה אחת: תרגיל קצר מתוך הספר \"עומדים על הרגליים\" וקישור להאזנה.\n"
                         "כדי להפסיק בכל רגע – לשלוח את המילה: עצור"))
        elif text in ("עצור", "/stop", "הסרה", "stop"):
            if people.pop(cid, None) is not None:
                left += 1
                tg("sendMessage", chat_id=cid, text="הפסקנו. תודה שהשתתפת! אפשר לחזור בכל זמן דרך הקישור לאתגר.")
        time.sleep(0.2)

    sent = 0
    t = today().isoformat()
    # הושהה 26.12.2026: רם העביר את ההודעות היומיות לניהול של Muse. ההרשמה וההסרה ממשיכות לעבוד.
    # להפעלה מחדש: למחוק את הקובץ challenge/paused.txt
    paused = (ROOT / "challenge" / "paused.txt").exists()
    for cid, p in ([] if paused else list(people.items())):
        if p["last"] == t or p["sent"] >= len(all_days):
            continue
        day = all_days[p["sent"]]
        r = tg("sendMessage", chat_id=cid, text=message(day), parse_mode="HTML", disable_web_page_preview="true")
        if r.get("ok"):
            p["sent"] += 1
            p["last"] = t
            sent += 1
            if p["sent"] >= len(all_days):
                tg("sendMessage", chat_id=cid, parse_mode="HTML",
                   text=("🎉 <b>סיימתם 21 יום!</b> כל הכבוד על ההתמדה.\n"
                         f"אפשר להמשיך עם כל 48 המפגשים של הספר, בחינם: {SITE}?utm_source=telegram&utm_medium=bot&utm_campaign=challenge21_done"))
        elif r.get("error_code") == 403:  # המשתמש חסם את הבוט – מוציאים מהרשימה
            people.pop(cid, None)
        elif r.get("network_error"):  # אין חיבור לטלגרם – עוצרים, שומרים, ומנסים שוב בריצה הבאה
            print("עוצרים את השליחה בריצה הזו בגלל תקלת רשת; מי שלא קיבל יקבל בריצה הבאה")
            break
        time.sleep(0.5)  # קצב רגוע, הרבה מתחת למגבלות של טלגרם

    livriut.send_daily(data, tg)  # פעם ביום, מ-08:00 שעון ישראל

    data["stats"] = {"active": len(people), "joined_total": data.get("stats", {}).get("joined_total", 0) + joined}
    save(data)
    (ROOT / "challenge" / "stats.json").write_text(json.dumps({**data["stats"], "updated": t}), encoding="utf-8")
    print("נרשמת לדוח הבוקר:", "כן" if reg else ("כבר רשום" if data.get("report_chat") else "עדיין לא"))
    print(f"הצטרפו {joined}, עזבו {left}, נשלחו {sent} הודעות, משתתפים פעילים: {len(people)}")


# ---------- דף האתגר באתר ----------
def site():
    rows = "\n".join(f'<li><b>יום {d["n"]}:</b> {html.escape(d["title"])}</li>' for d in days())
    page = f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-SBTMXW0SRL"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config","G-SBTMXW0SRL");</script>
<title>אתגר 21 יום על הרגליים – תרגול קצר לשיווי משקל, בחינם</title>
<meta name="description" content="אתגר חינמי של 21 יום: כל יום תרגיל קצר לשיווי משקל מתוך הספר עומדים על הרגליים, בהשראת צ'יקונג וטאי צ'י. מצטרפים בלחיצה בטלגרם.">
<meta property="og:title" content="אתגר 21 יום על הרגליים"><meta property="og:image" content="{SITE}og.jpg">
<style>body{{font-family:Heebo,Arial,sans-serif;background:#f6efe1;color:#1f2a37;margin:0;line-height:1.6}}
main{{max-width:720px;margin:0 auto;padding:28px 18px 50px}}h1{{font-size:30px;margin:0 0 8px;color:#2d3b2f}}
.btn{{display:inline-block;background:#229ED9;color:#fff;padding:14px 26px;border-radius:999px;font-weight:800;text-decoration:none;font-size:19px;margin:14px 0}}
.box{{background:#fff;border-radius:16px;padding:16px 20px;margin:16px 0;box-shadow:0 4px 14px #0001}}ol,ul{{padding-right:20px}}
.note{{font-size:14px;color:#555}}</style></head><body><main>
<h1>🌱 אתגר 21 יום על הרגליים</h1>
<p>21 יום, תרגיל קצר אחד ביום – מתוך הספר <b>"עומדים על הרגליים"</b> של רם שמריהו מנשה: תרגול עדין לשיווי משקל, בהשראת צ'יקונג וטאי צ'י. בחינם.</p>
<a class="btn" href="{JOIN}" onclick="try{{gtag('event','challenge_join_click')}}catch(e){{}}">✈️ להצטרפות בטלגרם</a>
<div class="box"><b>איך זה עובד?</b><ul>
<li>לוחצים על הכפתור, ובטלגרם לוחצים "התחל" (Start).</li>
<li>כל יום מגיעה הודעה אחת: תרגיל של כ-5 דקות וקישור להאזנה למפגש.</li>
<li>רוצים להפסיק? שולחים לבוט את המילה "עצור".</li></ul></div>
<div class="box"><b>21 הימים</b><ol style="list-style:none;padding:0">{rows}</ol></div>
<p class="note">מתרגלים ליד כיסא יציב, בקצב שלכם. התרגול אינו מחליף ייעוץ רפואי; אם יש מצב רפואי – מתייעצים עם הרופא לפני שמתחילים.</p>
<p class="note">💌 מעדיפים מייל? <a href="../subscribe/">הרשמה לעדכונים</a> – עם מתנה: 7 תרגילי בוקר (PDF). · <a href="../">לדף הבית</a></p>
</main></body></html>
"""
    out = ROOT / "docs" / "challenge" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print("נבנה", out)


if __name__ == "__main__":
    site() if (sys.argv[1:] == ["site"]) else run()
