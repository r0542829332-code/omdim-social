#!/usr/bin/env python3
"""פוסט פוראוור אחד בערב לערוץ הטלגרם, מתוך forever_posts.json (ביקש רם 26.12.2026: "לפרסם", לסדרה של 27.12–2.1).
פייסבוק, אינסטגרם ו-Threads לא מכאן: אותם פוסטים מחכים ל-Muse בתיבת פרסום.
רק הפוסט של היום (לפי שעון ישראל), פעם אחת. אין פוסט להיום – לא עושה כלום.
התמונה: תמונת המוצר מאתר פוראוור (רם משווק פוראוור ואישר שימוש בתמונות האתר).
בלי הבטחות רפואיות; גילוי נאות על קישור השותף בכל פוסט (כללי טלגרם וחוק הגנת הצרכן)."""
import datetime, io, json, sys
from pathlib import Path
from zoneinfo import ZoneInfo
from PIL import Image
import networks, post

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "forever_posts.json").read_text(encoding="utf-8"))
NOTE = "גילוי נאות: זה קישור שותף שלי, ואני מקבל עמלה על רכישה דרכו.\nהמוצרים אינם תרופה, והתוכן אינו מחליף ייעוץ רפואי."


def main():
    today = datetime.datetime.now(ZoneInfo("Asia/Jerusalem")).date().isoformat()
    p = next((x for x in DATA["posts"] if x["date"] == today), None)
    if not p:
        print("אין פוסט פוראוור להיום"); return
    state = post.load_state()
    done = state.setdefault("forever_daily", [])
    if today in done:
        print("כבר פורסם היום"); return
    if "telegram" not in networks.available():
        print("אין TELEGRAM_BOT_TOKEN – מדלג"); return
    tail = f"להזמנה מהחנות שלי: {DATA['link']}\n{NOTE}"
    try:
        img = Image.open(io.BytesIO(post.http(p["img"]))).convert("RGBA")
    except Exception as e:  # אתר פוראוור לא החזיר תמונה – מפרסמים טקסט בלבד, פעם אחת
        print("התמונה לא ירדה:", e)
        r = networks._call(f"https://api.telegram.org/bot{networks.TG}/sendMessage",
                           chat_id=networks.TG_CHAT, text=p["body"] + "\n\n" + tail)
        mid = r["result"]["message_id"]
    else:
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        bg.thumbnail((1600, 1600))
        path = ROOT / "forever_today.jpg"
        bg.save(path, "JPEG", quality=88)
        mid = networks.telegram(path, p["body"], tail)
    print("טלגרם: פורסם", p["headline"], mid)
    done.append(today)
    post.save_state(state)


if __name__ == "__main__":
    sys.exit(main())
