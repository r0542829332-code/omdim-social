#!/usr/bin/env python3
"""
פוסט תוכן יומי לעמוד הפייסבוק ולאינסטגרם, מתוך content_queue.json (30 פוסטים, אושר ע"י רם ב-1.12.2026).

בכל ריצה: לוקח את הפוסט הבא שעוד לא פורסם, מכין לו תמונה (1080x1350) עם כותרת בעברית,
ומפרסם כתמונה בעמוד הפייסבוק ובאינסטגרם (Graph API הרשמי). פוסט אחד ביום. לא מפרסם לקבוצות.
המצב נשמר ב-state.json תחת content_facebook / content_instagram (מספרי הפוסטים שפורסמו).

  python content_post.py make     - רק מכין את התמונה והכיתוב לתיקייה out/ (בדיקה)
  python content_post.py publish  - מכין ומפרסם
"""
import json, time
import utm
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


def font(size, weight):
    f = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.BASIC)
    f.set_variation_by_name(weight)
    return f


def card(p, path):
    W, H = 1080, 1350
    covers = {"nega/": ROOT / "books/nega/cover.jpg", "mila/": ROOT / "books/mila/cover.jpg",
              "pensia/": ROOT / "books/pensia/cover.jpg", "refua/": ROOT / "refua/cover.jpg"}
    cov = next((c for k, c in covers.items() if p.get("link", "").endswith(k) and c.exists()), ROOT / "cover.jpg")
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
        fg = cover.resize((520, 520))
        bg.paste(fg, ((W - 520) // 2, 700))
        kicker, foot = p.get("kicker", "ספר שמע · עומדים על הרגליים"), "רם שמריהו מנשה · האזנה חינם"
    d = ImageDraw.Draw(bg)

    def center(text, f, y, fill):
        vis = get_display(text)
        d.text(((W - d.textlength(vis, font=f)) / 2, y), vis, font=f, fill=fill,
               stroke_width=3, stroke_fill=(0, 0, 0))

    center(kicker, font(48, "Medium"), 140, (255, 214, 140))
    y = 250
    for line in post.wrap_rtl(d, p["headline"], font(92, "Bold"), W - 140)[:3]:
        center(line, font(92, "Bold"), y, (255, 255, 255))
        y += 118
    center(foot, font(42, "Medium"), H - 110, (240, 240, 240))
    bg.save(path, quality=90)


TG_CHANNEL = "https://t.me/omdim_al_haraglayim"


def caption(p, network):
    # קישור אחד ברור לפעולה: לסירוגין אתגר 21 יום / מתנה (ביקש רם 9.12.2026)
    alt = (len(p.get("headline", "")) % 2 == 0)
    if p["type"] == "product":  # כבר מסתיים ב"החנות שלי כמפיץ מורשה של FOREVER" + הקישור
        routine = ("🌿 אצלי זה חלק משגרת בוקר: 15 דקות תרגול, ואחר כך רגע של טיפוח. "
                   + (f"7 תרגילי הבוקר בחינם: {utm.tag(HOME + 'subscribe/', network, 'product')}" if network == "facebook" else "7 תרגילי הבוקר בחינם – הקישור בפרופיל"))
        return f"{p['text']}\n\n{routine}\n\n{PRODUCT_TAGS}"
    if p.get("link"):  # פוסט של ספר אחר או פוסט עונתי עם קישור משלו (12.12.2026)
        link = (f"🎧 {p.get('cta', 'להאזנה חינם ולפרקים לדוגמה במתנה')}: {utm.tag(p['link'], network, 'content')}" if network == "facebook"
                else f"🎧 {p.get('cta', 'להאזנה חינם ולפרקים לדוגמה במתנה')} – הקישור בפרופיל")
        return f"{p['text']}\n\n{link}\n{p.get('disclaimer', DISCLAIMER)}\n\n{p.get('tags', BASE_TAGS)}".strip()
    if network == "facebook":
        link = (f"🌱 אתגר 21 יום – תרגיל קצר כל יום, בחינם: {utm.tag(HOME + 'challenge/', 'facebook', 'content')}" if alt else
                f"🎁 7 תרגילי בוקר לשיווי משקל (PDF חינם): {utm.tag(HOME + 'subscribe/', 'facebook', 'content')}")
        link += f"\n✈️ ערוץ הטלגרם: {TG_CHANNEL}"
    else:
        link = "🌱 אתגר 21 יום ו-🎁 7 תרגילי בוקר חינם – הקישור בפרופיל"
    return f"{p['text']}\n\n{link}\n{DISCLAIMER}\n\n{BASE_TAGS} {p.get('tag', '')}".strip()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "make"
    queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    state = post.load_state()
    done = {n: set(state.get(f"content_{n}", [])) for n in ("facebook", "instagram")}
    today = time.strftime("%Y-%m-%d")

    def pending(i):
        return i not in done["facebook"] or i not in done["instagram"]

    def in_season(q):  # פוסט עונתי: רק בין "from" ל-"until"
        return q.get("from", "0000") <= today <= q.get("until", "9999")
    nxt = next((i for i in range(len(queue)) if pending(i) and "from" in queue[i] and in_season(queue[i])), None)
    if nxt is None:
        nxt = next((i for i in range(len(queue)) if pending(i) and "from" not in queue[i]), None)
    if nxt is None:
        print("כל 30 הפוסטים כבר פורסמו")
        return
    p = queue[nxt]
    post.OUT.mkdir(exist_ok=True)
    img = post.OUT / f"content_{nxt + 1:02d}.jpg"
    card(p, img)
    (post.OUT / f"content_{nxt + 1:02d}.txt").write_text(caption(p, "facebook"), encoding="utf-8")
    print(f"פוסט {nxt + 1}: {p['headline']}")
    if mode != "publish":
        return
    errors = []
    if post.FB_PAGE_ID and nxt not in done["facebook"]:
        try:
            r = post.graph_post(f"{post.FB_PAGE_ID}/photos",
                                {"url": f"{post.PUBLIC_BASE}/{img.name}", "message": caption(p, "facebook")})
            state.setdefault("content_facebook", []).append(nxt)
            print("פייסבוק:", r.get("id"))
        except Exception as e:
            errors.append(f"facebook: {e}")
    if post.IG_USER_ID and nxt not in done["instagram"]:
        try:
            c = post.graph_post(f"{post.IG_USER_ID}/media",
                                {"image_url": f"{post.PUBLIC_BASE}/{img.name}", "caption": caption(p, "instagram")[:2200]})
            for _ in range(30):
                st = post.graph_get(c["id"], {"fields": "status_code"})
                if st.get("status_code") in ("FINISHED", "ERROR"):
                    break
                post.time.sleep(5)
            r = post.graph_post(f"{post.IG_USER_ID}/media_publish", {"creation_id": c["id"]})
            state.setdefault("content_instagram", []).append(nxt)
            print("אינסטגרם:", r.get("id"))
        except Exception as e:
            errors.append(f"instagram: {e}")
    post.save_state(state)
    if errors:
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
