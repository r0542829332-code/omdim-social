"""מערכת "לבריאות" (ביקש רם 23.12.2026) – הודעה אחת ביום ב-08:00 (שעון ישראל) לכל מי שנרשם, דרך הבוט בטלגרם.

הרשמה:  https://t.me/omdim_ram_menashe_bot?start=livriut
ביטול:  https://t.me/omdim_ram_menashe_bot?start=livriut_stop  (מופיע בסוף כל הודעה; גם המילה "הסרה" עובדת)
דף הסבר באתר: docs/livriut/index.html

התוכן וההפעלה נשמרים בקובץ הגלוי challenge/livriut_settings.json:
  "content" – הטקסט שנשלח כל בוקר (אפשר קישור, אפשר כמה שורות).
  "schedule" – תוכן לפי תאריך: {"2026-12-25": "..."}. בכל יום נשלח התוכן של התאריך האחרון שהגיע (עד היום כולל);
               אם אין תאריך כזה – "content". כך תוכן חדש נשאר עד שמחליפים אותו.
  "active"  – false: נרשמים מתקבלים, אבל השליחה היומית עוד לא פועלת.
רם יכול להחליף את התוכן גם מהטלגרם: לשלוח לבוט הודעה שמתחילה ב"תוכן:" ואחריה התוכן החדש
(עובד רק מהצ'אט שרשום לדוח הבוקר, כלומר רק מהטלגרם של רם).

רשימת הנרשמים נשמרת מוצפנת יחד עם משתתפי האתגר (challenge/participants.enc, מפתח "livriut").
השליחה היא רק למי שלחץ בעצמו על קישור ההרשמה (כללי טלגרם לבוטים), בקצב רגוע, עם קישור ביטול בכל הודעה.
קצב: כל פנייה לטלגרם עוברת דרך polite.py – לפחות 2 שניות בין פניות (כולל הודעות "ברוכים הבאים" וביטול),
ועוד חצי שנייה בין הודעות יומיות. כלומר פחות מהודעה אחת בשנייה, הרבה מתחת למגבלה של טלגרם (כ-30 בשנייה לשידור,
והודעה אחת בשנייה לאותו צ'אט). על שגיאה 429 polite.py מחכה בדיוק retry_after שטלגרם ביקש ומנסה שוב;
אם עדיין 429 – עוצרים ומשלימים בהרצה הבאה.
"""
import datetime as dt
import html
import json
import time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
BOT = "omdim_ram_menashe_bot"
JOIN = f"https://t.me/{BOT}?start=livriut"
LEAVE = f"https://t.me/{BOT}?start=livriut_stop"
SETTINGS = ROOT / "challenge" / "livriut_settings.json"
STATS = ROOT / "challenge" / "livriut_stats.json"
SEND_AT = (8, 0)
NAME = "לבריאות"


def now_il():
    return dt.datetime.now(ZoneInfo("Asia/Jerusalem"))


def settings():
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def content_for(s, day):
    """התוכן של יום מסוים: התאריך האחרון ב-schedule שאינו אחרי day, ואם אין – content."""
    past = sorted(d for d in s.get("schedule", {}) if d <= day)
    return s["schedule"][past[-1]] if past else s["content"]


def _state(data):
    return data.setdefault("livriut", {"subs": {}, "last": "", "joined_total": 0})


def _forget(st, cid):
    """מחיקה מלאה מהרשימה (תנאי טלגרם למפתחי בוטים 4.2: מחיקת מידע לפי בקשה)."""
    st["done_today"] = [c for c in st.get("done_today", []) if c != cid]
    return st["subs"].pop(cid, None)


def handle(data, tg, chat_id, text):
    """מטפל בהודעה לבוט אם היא שייכת ל"לבריאות". מחזיר True אם טופלה כאן."""
    st, cid = _state(data), str(chat_id)
    if text.split("@")[0] in ("/privacy", "/developer_info"):  # מדיניות הפרטיות הסטנדרטית של טלגרם לבוטים, סעיפים 3.1, 7.3
        tg("sendMessage", chat_id=cid, disable_web_page_preview="true",
           text=("הבוט מופעל על ידי רם שמריהו מנשה, באופן עצמאי (לא מטעם טלגרם).\n"
                 "חלה מדיניות הפרטיות הסטנדרטית של טלגרם לבוטים: https://telegram.org/privacy-tpa\n"
                 f"ב\"{NAME}\" נשמר רק מזהה הצ'אט, מוצפן, ורק כדי לשלוח את ההודעה היומית. בביטול הוא נמחק מהרשימה.\n"
                 f"לביטול ומחיקה: {LEAVE}"))
        return True
    if text.startswith("/start livriut_stop"):
        if _forget(st, cid) is not None:
            tg("sendMessage", chat_id=cid, text=f"ההרשמה ל\"{NAME}\" בוטלה, ולא יגיעו יותר הודעות יומיות. תודה! 🌿\n"
                                                f"אפשר לחזור בכל זמן: {JOIN}")
        else:
            tg("sendMessage", chat_id=cid, text=f"את/ה לא רשום/ה ל\"{NAME}\", אז אין מה לבטל.")
        return True
    if text.startswith("/start livriut"):
        if cid not in st["subs"]:
            st["subs"][cid] = {"since": now_il().date().isoformat()}
            st["joined_total"] = st.get("joined_total", 0) + 1
            tg("sendMessage", chat_id=cid, parse_mode="HTML", disable_web_page_preview="true",
               text=(f"ברוכים הבאים ל<b>{NAME}</b> 🌿\n"
                     "כל בוקר ב-08:00 תגיע לכאן הודעה אחת עם התוכן של היום.\n"
                     "נשמר רק מזהה הצ'אט שלך, מוצפן, ורק לשליחה הזו. בביטול הוא נמחק. פרטים: /privacy\n\n"
                     f"לביטול ההרשמה בכל רגע: {LEAVE}"))
        else:
            tg("sendMessage", chat_id=cid, text=f"את/ה כבר רשום/ה ל\"{NAME}\" 🌿 ההודעה הבאה תגיע ב-08:00.")
        return True
    if text in ("הסרה", "עצור", "/stop", "stop") and cid in st["subs"]:
        _forget(st, cid)
        tg("sendMessage", chat_id=cid, text=f"ההרשמה ל\"{NAME}\" בוטלה. אפשר לחזור בכל זמן: {JOIN}")
        return text == "הסרה"  # "עצור" ממשיך גם לאתגר, אם המשתתף רשום גם שם
    if text.startswith("תוכן:") and data.get("report_chat") and str(data["report_chat"]) == cid:
        new = text[len("תוכן:"):].strip()
        if new:
            s, now = settings(), now_il()
            st_ = _state(data)
            # חל מההודעה הבאה: היום אם עוד לא נשלח (לפני 08:00), אחרת ממחר
            sent_today = st_.get("last") == now.date().isoformat() or (now.hour, now.minute) >= SEND_AT
            day = (now.date() + dt.timedelta(days=1 if sent_today else 0)).isoformat()
            s.setdefault("schedule", {})[day] = new
            s["changed"] = now.isoformat(timespec="minutes")
            SETTINGS.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
            tg("sendMessage", chat_id=cid, text=f"✅ התוכן של \"{NAME}\" עודכן. מעכשיו יישלח כל בוקר:\n\n{new}")
        return True
    return False


CHANNEL = "@omdim_al_haraglayim"  # ערוץ הטלגרם של רם (הבוט מנהל בו עם הרשאת פרסום)


def announce(tg):
    """פוסט הזמנה חד-פעמי לערוץ הטלגרם של רם, רק אחרי אישור שלו (ביקש 29.12.2026).
    בקובץ ההגדרות: "announce": {"at": "YYYY-MM-DDTHH:MM", "text": "...", "approved": "..."}.
    נשלח פעם אחת בלבד, בהרצה הראשונה אחרי השעה שנקבעה; אחרי השליחה נשמר "done" עם מספר ההודעה."""
    s = settings()
    a = s.get("announce")
    if not a or a.get("done") or now_il().strftime("%Y-%m-%dT%H:%M") < a["at"]:
        return
    r = tg("sendMessage", chat_id=CHANNEL, text=a["text"])
    if r.get("ok"):
        a["done"] = now_il().isoformat(timespec="minutes")
        a["message_id"] = r["result"]["message_id"]
        SETTINGS.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{NAME}: פוסט ההזמנה פורסם בערוץ, הודעה מספר", a["message_id"])
    else:
        print(f"{NAME}: פרסום פוסט ההזמנה נכשל, ננסה שוב בהרצה הבאה:", str(r)[:200])


def message(content):
    return (f"🌿 <b>{NAME}</b> – התוכן של היום\n\n{html.escape(content, quote=False)}\n\n"
            f"<i>התוכן אינו מחליף ייעוץ רפואי.</i>\n"
            f"לביטול ההרשמה: {LEAVE}")


def send_daily(data, tg):
    """שולח פעם אחת ביום, מ-08:00 שעון ישראל, אם השליחה הופעלה. בקצב רגוע, הרבה מתחת למגבלות טלגרם."""
    st, s, now = _state(data), settings(), now_il()
    today = now.date().isoformat()
    sent = 0
    if not s.get("active") or today < s.get("start", ""):
        print(f"{NAME}: השליחה היומית עוד לא פועלת (active={s.get('active')}, מתחילה {s.get('start', '-')}). נרשמים: {len(st['subs'])}")
    elif (now.hour, now.minute) < SEND_AT or st.get("last") == today:
        print(f"{NAME}: לא עכשיו (נשלח כבר היום או לפני 08:00). נרשמים: {len(st['subs'])}")
    else:
        done = set(st.get("done_today", [])) if st.get("day") == today else set()
        st["day"] = today
        text = message(content_for(s, today))
        stopped = False
        for cid in list(st["subs"]):
            if cid in done:
                continue
            r = tg("sendMessage", chat_id=cid, text=text, parse_mode="HTML")
            if r.get("ok"):
                done.add(cid)
                sent += 1
            elif r.get("error_code") == 403:  # חסם את הבוט – מוציאים מהרשימה
                _forget(st, cid)
            elif r.get("network_error") or r.get("error_code") == 429:
                # תקלת רשת, או שטלגרם ביקש להאט גם אחרי ההמתנה שביקש (polite.py כבר חיכה retry_after וניסה שוב).
                # לא ממשיכים להציף: שומרים מי כבר קיבל, ומי שלא קיבל יקבל בהרצה הבאה (כל שעה).
                stopped = True
                break
            time.sleep(0.5)  # בנוסף למרווח של 2 שניות בין כל פנייה לטלגרם (polite.py): פחות מהודעה אחת בשנייה
        st["done_today"] = sorted(done)
        if not stopped:
            st["last"] = today
        print(f"{NAME}: נשלחו {sent} הודעות" + (" (נעצר בגלל תקלת רשת או בקשת האטה מטלגרם; ימשיך בהרצה הבאה)" if stopped else ""))
    STATS.write_text(json.dumps({"subscribers": len(st["subs"]), "joined_total": st.get("joined_total", 0),
                                 "last_send": st.get("last", ""), "sent_last_run": sent, "updated": today}),
                     encoding="utf-8")
