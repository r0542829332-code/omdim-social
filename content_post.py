#!/usr/bin/env python3
"""
"כרטיס היצירה" של היום, לפי plan.py: ספר, אפליקציה, הרצאה, ספר שמע או מוצר – נושא אחר בכל פעם (ביקש רם 16.12.2026).

המקורות: content_queue.json (פוסטים מוכנים, אושר ע"י רם ב-1.12.2026) וכל ספרי החנות (books.json).
מכין תמונה (1080x1350) ומפרסם בפייסבוק, אינסטגרם, Threads וטלגרם (ממשקים רשמיים). כרטיס אחד ביום. לא מפרסם לקבוצות.

  python content_post.py make     - רק מכין את התמונה והכיתוב לתיקייה out/ (בדיקה)
  python content_post.py publish  - מכין ומפרסם
"""
import datetime, io, json, urllib.parse, urllib.request
import networks, plan, utm
import sys
from pathlib import Path

from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import post

ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "content_queue.json"
HOME = "https://r0542829332-code.github.io/omdim-social/"
FONT = ROOT / "Heebo.ttf"
BASE_TAGS = "#עומדים_על_הרגליים #שיווי_משקל #מניעת_נפילות #גיל_הזהב #צ׳יקונג #טאי_צ׳י #ספר_שמע #הליכה_בטוחה"
PRODUCT_TAGS = "#איכות_חיים #פוראוור #אלוורה #טיפוח #שגרה_טובה"
DISCLAIMER = "התרגול אינו מחליף ייעוץ רפואי."
PODCAST = "https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob"
# גילוי נאות בכל פוסט של FOREVER (ביקש רם 20.12.2026): מי שמקבל עמלה על מכירה אומר את זה בפשטות.
# מתאים לכללי התוכן המסחרי של Meta ולחוק הגנת הצרכן. בלי הבטחות לריפוי או לתוצאה בריאותית.
FOREVER_NOTE = "גילוי נאות: אני מפיץ עצמאי של FOREVER ומקבל עמלה על רכישה דרך הקישור."


def font(size, weight):
    f = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.BASIC)
    f.set_variation_by_name(weight)
    return f


def card(p, path):
    W, H = 1080, 1350
    covers = {"nega/": ROOT / "books/nega/cover.jpg", "mila/": ROOT / "books/mila/cover.jpg",
              "pensia/": ROOT / "books/pensia/cover.jpg", "refua/": ROOT / "refua/cover.jpg"}
    cov = next((c for k, c in covers.items() if p.get("link", "").endswith(k) and c.exists()), ROOT / "cover.jpg")
    if p.get("cover") and (ROOT / p["cover"]).exists():
        cov = ROOT / p["cover"]
    if p.get("img"):
        cov = io.BytesIO(post.http(p["img"]))
    cover = Image.open(cov).convert("RGB")
    if p["type"] == "product":  # רקע ירוק רך לפוסטי איכות חיים, בלי לוגו
        bg = Image.new("RGB", (W, H), (46, 107, 79))
        top = Image.new("RGB", (W, H), (178, 211, 168))
        mask = Image.linear_gradient("L").resize((W, H))
        bg = Image.composite(bg, top, mask)
        kicker, foot = "איכות חיים", "רם מנשה · ספרים, הרצאות ומוצרי אלוורה"
    else:
        s = max(W / cover.width, H / cover.height)
        bg = cover.resize((int(cover.width * s), int(cover.height * s))).crop((0, 0, W, H))
        bg = bg.filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.55))
        fg = cover.copy()
        fg.thumbnail((700, 520)) if cover.width > cover.height else fg.thumbnail((520, 520))
        bg.paste(fg, ((W - fg.width) // 2, 700))
        kicker, foot = p.get("kicker", "ספר שמע · עומדים על הרגליים"), p.get("foot", "רם שמריהו מנשה · האזנה חינם")
    d = ImageDraw.Draw(bg)

    def center(text, f, y, fill):
        vis = get_display(text)
        d.text(((W - d.textlength(vis, font=f)) / 2, y), vis, font=f, fill=fill,
               stroke_width=3, stroke_fill=(0, 0, 0))

    center(kicker, font(48, "Medium"), 140, (255, 214, 140))
    y = 250
    size = 92
    while len(post.wrap_rtl(d, p["headline"], font(size, "Bold"), W - 140)) * size > 290 and size > 56:
        size -= 6
    for line in post.wrap_rtl(d, p["headline"], font(size, "Bold"), W - 140)[:4]:
        center(line, font(size, "Bold"), y, (255, 255, 255))
        y += int(size * 1.28)
    center(foot, font(42, "Medium"), H - 110, (240, 240, 240))
    bg.save(path, quality=90)


TG_CHANNEL = "https://t.me/omdim_al_haraglayim"


MARK = "\u2063"  # סימן בלתי נראה: מפריד בין גוף הפוסט לקישור, כדי שב-Threads ובטלגרם הקישור לא ייחתך


def caption(p, network):
    cap = _caption(p, network)
    return cap if network in ("threads", "telegram") else cap.replace(MARK, "")


def _caption(p, network):
    net = "" if network == "instagram" else network  # באינסטגרם קישורים לא לחיצים
    # קישור אחד ברור לפעולה: לסירוגין אתגר 21 יום / מתנה (ביקש רם 9.12.2026)
    alt = (len(p.get("headline", "")) % 2 == 0)
    if p["type"] == "product":  # כבר מסתיים ב"החנות שלי כמפיץ מורשה של FOREVER" + הקישור
        routine = ("🌿 אצלי זה חלק משגרת בוקר: 15 דקות תרגול, ואחר כך רגע של טיפוח. "
                   + (f"7 תרגילי הבוקר בחינם: {utm.tag(HOME + 'subscribe/', net, 'product')}" if net else "7 תרגילי הבוקר בחינם – הקישור בפרופיל"))
        if network == "threads":  # מקוצר: הקישור לחנות הוא הסיומת
            txt, _, shop = p["text"].rpartition(" ")
            return f"{txt}\n{FOREVER_NOTE}\n\n{MARK}🌿 {shop}"
        return f"{p['text']}\n{FOREVER_NOTE}\n\n{MARK}{routine}\n\n{PRODUCT_TAGS}"
    if p.get("link"):  # פוסט של ספר אחר או פוסט עונתי עם קישור משלו (12.12.2026)
        cta = p.get("cta", "להאזנה חינם ולפרקים לדוגמה במתנה")
        icon = p.get("icon", "📖" if p["type"] == "book" else "🎧")
        link = f"{icon} {cta}: {utm.tag(p['link'], net, 'content')}" if net else f"{icon} {cta} – הקישור בפרופיל"
        if net and p["type"] == "book" and "spotify.com" not in p["link"]:  # גם הפודקאסט ליד בוקפוד (ביקש רם 1.1.2027)
            link += f"\n🎧 הפודקאסט בספוטיפיי: {PODCAST}"
        return f"{p['text']}\n\n{MARK}{link}\n{p.get('disclaimer', DISCLAIMER)}".rstrip() + f"\n\n{p.get('tags', BASE_TAGS)}".rstrip()
    if net:
        link = (f"🌱 אתגר 21 יום – תרגיל קצר כל יום, בחינם: {utm.tag(HOME + 'challenge/', net, 'content')}" if alt else
                f"🎁 7 תרגילי בוקר לשיווי משקל (PDF חינם): {utm.tag(HOME + 'subscribe/', net, 'content')}")
        if network == "facebook":
            link += f"\n✈️ ערוץ הטלגרם: {TG_CHANNEL}"
    else:
        link = "🌱 אתגר 21 יום ו-🎁 7 תרגילי בוקר חינם – הקישור בפרופיל"
    return f"{p['text']}\n\n{MARK}{link}\n{DISCLAIMER}\n\n{BASE_TAGS} {p.get('tag', '')}".strip()


def book_cards():
    """כרטיס לכל ספר בחנות בוקפוד (books.json) – תיאור הספר כפי שהוא בחנות, הכריכה והקישור לרכישה."""
    out = []
    for b in json.loads((ROOT / "books.json").read_text(encoding="utf-8")):
        short = networks.cut(b["t"], 45) if len(b["t"]) > 45 else b["t"]
        out.append({"id": "book:" + b["u"].rsplit("-", 1)[-1], "type": "book", "topic": "bookpod", "kicker": "מדף הספרים שלי", "headline": short, "img": b["img"],
                    "foot": "רם שמריהו מנשה · בוקפוד", "text": f"📚 {b['t']}\n\n{b['d']}",
                    "link": "https://bookpod.co.il/book/" + urllib.parse.quote(b["u"]), "cta": "לפרטים ולרכישה בבוקפוד", "disclaimer": "",
                    "tags": "#ספרים #ספר_מומלץ #קוראים #ספרות_עברית #בוקפוד"})
    return out


def topic(p):
    """נושא הכרטיס, לסבב: כל פעם הנושא שהכי הרבה זמן לא עלה – כדי שכל היצירות יקבלו מקום."""
    if p.get("topic"):
        return p["topic"]
    if p["type"] == "product":
        return "forever"
    return p["link"].rstrip("/").rsplit("/", 1)[-1] if p.get("link") else "omdim"


def choose(state):
    queue = [dict(p, id=i) for i, p in enumerate(json.loads(QUEUE.read_text(encoding="utf-8")))] + book_cards()
    day = state.get("content_day", {})
    if day.get("date") == plan.today():  # ריצה חוזרת באותו יום: אותו כרטיס, רק לרשתות שחסרות
        return next((p for p in queue if p["id"] == day["id"]), None), day
    used = set(state.get("content_facebook", [])) | set(state.get("content_instagram", [])) | set(state.get("content_books", [])) | set(state.get("content_telegram", []))  # מ-26.12.2026 רק טלגרם מתפרסם מכאן
    fresh = [p for p in queue if p["id"] not in used and p.get("from", "0000") <= plan.today() <= p.get("until", "9999")]
    pinned = [p for p in fresh if p.get("pin")]  # פוסט שנקבע לתאריך מסוים (שבוע ההשקה) קודם לסבב
    if pinned:
        return pinned[0], {"date": plan.today(), "id": pinned[0]["id"], "done": []}
    if not fresh:  # כל הכרטיסים עלו – ספרי החנות מתחילים סבב חדש
        state["content_books"] = []
        fresh = book_cards()
    order = state.get("content_topics", [])  # מהישן לחדש
    soon = [p for p in fresh if p.get("until") and (datetime.date.fromisoformat(p["until"]) - plan.now().date()).days <= 5]
    # מה שעובד מקבל יותר מקום (ביקש רם 16.12.2026): תרגילי שיווי המשקל וסל שיקום עולים בערך פי שניים מנושא רגיל
    top = {"omdim": 3, "zchut": 3}
    p = min(soon or fresh, key=lambda p: (order.index(topic(p)) - top.get(topic(p), 0)) if topic(p) in order else -99)
    return p, {"date": plan.today(), "id": p["id"], "done": []}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "make"
    state = post.load_state()
    p, day = choose(state)
    if not p:
        print("אין כרטיס להיום"); return
    post.OUT.mkdir(exist_ok=True)
    img = post.OUT / f"content_{plan.today()}.jpg"
    print(f"הכרטיס של היום: {p['headline']} (נושא: {topic(p)})")
    if mode != "publish":
        card(p, img)
        img.with_suffix(".txt").write_text(caption(p, "facebook"), encoding="utf-8")
        return
    nets = networks.available()
    if plan.now().weekday() == plan.QA_DAY and not p.get("pin"):  # ביום רביעי היצירה בטלגרם וב-Threads היא השאלה השבועית; פוסט שנקבע לתאריך עולה בכל זאת (27.12.2026)
        nets = [n for n in nets if n not in ("telegram", "threads")]
    url, errors = f"{post.PUBLIC_BASE}/{img.name}", []
    for net in nets:
        if net in day["done"]:
            continue
        try:
            cap = caption(p, net)
            if net in ("threads", "telegram"):
                body, _, tail = cap.partition("\n\n" + MARK)
                pid = networks.threads(body, tail.split("\n")[0]) if net == "threads" else networks.telegram(img, body, tail)
            else:
                pid = getattr(networks, net)(url, cap)
            day["done"].append(net)
            print(f"פורסם ב-{net}:", pid, flush=True)
        except Exception as e:
            errors.append(f"{net}: {e}")
            print("שגיאה:", errors[-1], flush=True)
        state["content_day"] = day
        if day["done"]:
            if isinstance(p["id"], int):
                for n in day["done"]:
                    lst = state.setdefault(f"content_{n}", [])
                    if p["id"] not in lst:
                        lst.append(p["id"])
            elif p["id"] not in state.setdefault("content_books", []):
                state["content_books"].append(p["id"])
            state["content_topics"] = [t for t in state.get("content_topics", []) if t != topic(p)] + [topic(p)]
        plan.log(state, "creation", p["headline"], day["done"], [x.split(":")[0] for x in errors])
        post.save_state(state)
    if errors:
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
