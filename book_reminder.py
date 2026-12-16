"""תזכורת יומית לרם לפרסם פוסט על ספר (ביקש 16.12.2026).
שולח רק לצ'אט הפרטי שלו בבוט הטלגרם: הודעת תזכורת, ואחריה פוסט מוכן להעתקה (reminders/book_posts.json).
לא מפרסם שום דבר ברשתות: תנאי ה-API של LinkedIn (סעיף 3.1) אוסרים פרסום אוטומטי, ולכן רם מפרסם בעצמו."""
import polite  # פניות מנומסות – ראו polite.py
import json, os, sys, time, urllib.parse
from pathlib import Path
import challenge, plan

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "stats" / "book_reminder.json"


def send(chat, text):
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[:4000], "disable_web_page_preview": "true"}).encode()
    with polite.urlopen(f"https://api.telegram.org/bot{challenge.TOKEN}/sendMessage", data=data, timeout=30) as r:
        if not json.loads(r.read()).get("ok"):
            sys.exit("הבוט לא שלח את ההודעה")


def main():
    if not challenge.TOKEN:
        sys.exit("חסר TELEGRAM_BOT_TOKEN")
    chat = challenge.load().get("report_chat")
    if not chat:
        sys.exit("רם עוד לא נרשם לבוט")
    posts = json.loads((ROOT / "reminders" / "book_posts.json").read_text(encoding="utf-8"))
    if os.environ.get("TEST", "").strip():
        send(chat, "✅ התזכורת היומית לפוסט על ספר פועלת.\nהתזכורת הראשונה תגיע מחר בסביבות 9:00, עם פוסט מוכן.")
        print("הודעת בדיקה נשלחה"); return
    st = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"next": 0, "last": ""}
    if st["last"] == plan.today():
        print("כבר נשלחה תזכורת היום"); return
    p = posts[st["next"] % len(posts)]
    # שומרים לפני השליחה, כדי שתקלה באמצע לא תגרום לשליחה כפולה
    STATE.write_text(json.dumps({"next": (st["next"] + 1) % len(posts), "last": plan.today()}), encoding="utf-8")
    send(chat, f"📚 תזכורת יומית: פוסט על ספר\nהיום: \"{p['book']}\"\n\n"
               "1. לחיצה ארוכה על ההודעה הבאה ← העתקה\n2. פתיחת LinkedIn והדבקה בפוסט חדש\n3. פרסום")
    time.sleep(2)
    send(chat, p["text"])
    print("נשלח:", p["book"])


if __name__ == "__main__":
    main()
