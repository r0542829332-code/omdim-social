"""כרטיסי תרגיל לפינטרסט (ביקש רם 7.12.2026): 7 תרגילי הבוקר מתוך הספר, כרטיס אנכי לכל תרגיל,
ופיד RSS (docs/pins_tips.xml) שפינטרסט קוראת לבד ומפרסמת ממנו פין – לפי הכללים של פינטרסט לפרסום מ-RSS.
כל פין מוביל לדף ההרשמה עם המתנה (7 תרגילי בוקר ב-PDF).
  python tip_pins.py
"""
import email.utils
import html
import time
from pathlib import Path

from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
HOME = "https://r0542829332-code.github.io/omdim-social/"
FONT = ROOT / "Heebo.ttf"

TIPS = [
    ("נשימת בטן", ["יד אחת על הבטן, אחת על החזה", "שואפים לאט דרך האף – הבטן מתמלאת", "נושפים ארוך יותר מהשאיפה"], "כמה נשימות רגועות"),
    ("עמידת העמוד", ["כפות הרגליים ברוחב הכתפיים", "ברכיים רכות, ראש כאילו תלוי בחוט", "נשימה איטית אל הבטן"], "פעמיים, 30 שניות עד דקה"),
    ("פתיחת השמיים", ["בשאיפה הידיים עולות עד גובה הכתפיים", "בנשיפה יורדות לאט, כמו על מים", "הברכיים מתכופפות מעט"], "שש פעמים"),
    ("העברת משקל לצדדים", ["מעבירים לאט את המשקל לרגל אחת", "עד שהרגל השנייה קלה", "מחזיקים רגע ועוברים לצד השני"], "שש פעמים לכל צד"),
    ("קימה מכיסא", ["על קצה הכיסא, האף מעל האצבעות", "בנשיפה קמים לעמידה מלאה", "מתיישבים לאט – הישבן מחפש את הכיסא"], "חמש פעמים"),
    ("עלייה על הבהונות", ["מאחורי הכיסא, ידיים על המשענת", "בשאיפה עולים לאט, בנשיפה יורדים", "אחר כך עמידה קצרה על העקבים"], "שמונה ושש פעמים"),
    ("עץ מתנדנד ברוח", ["עומדים ישר כמו גזע של עץ", "מטים מעט קדימה מהקרסוליים וחוזרים", "ואז מעט אחורה – תנועה קטנה מאוד"], "שמונה פעמים"),
]


def f(size, w="Bold"):
    fo = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.BASIC)
    fo.set_variation_by_name(w)
    return fo


def card(i, tip, path):
    W, H = 1000, 1500
    img = Image.new("RGB", (W, H), (246, 239, 225))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 260], fill=(45, 59, 47))

    def c(text, font, y, fill):
        v = get_display(text)
        d.text(((W - d.textlength(v, font=font)) / 2, y), v, font=font, fill=fill)

    c(f"תרגיל {i} מתוך 7 · תרגילי בוקר לשיווי משקל", f(36, "Medium"), 50, (242, 182, 50))
    c(tip[0], f(92), 120, (255, 255, 255))
    y = 360
    for n, line in enumerate(tip[1], 1):
        d.rounded_rectangle([70, y, 930, y + 190], radius=28, fill=(255, 253, 248), outline=(227, 217, 196), width=3)
        d.ellipse([820, y + 55, 900, y + 135], fill=(45, 59, 47))
        c2 = get_display(str(n))
        d.text((860 - d.textlength(c2, font=f(46)) / 2, y + 66), c2, font=f(46), fill=(255, 255, 255))
        v = get_display(line)
        fo = f(44, "Medium")
        while d.textlength(v, font=fo) > 700 and fo.size > 30:
            fo = f(fo.size - 2, "Medium")
        d.text((790 - d.textlength(v, font=fo), y + 70), v, font=fo, fill=(31, 42, 55))
        y += 220
    c(f"כמה? {tip[2]}", f(50), y + 20, (107, 78, 30))
    c("ליד כיסא יציב, בקצב שלכם", f(38, "Medium"), y + 100, (90, 90, 90))
    d.rectangle([0, H - 210, W, H], fill=(45, 59, 47))
    c("🎁 כל 7 התרגילים בקובץ PDF חינמי".replace("🎁 ", ""), f(46), H - 180, (255, 255, 255))
    c("מתוך הספר עומדים על הרגליים · רם שמריהו מנשה", f(34, "Medium"), H - 105, (242, 182, 50))
    img.save(path, quality=88)


def main():
    out = ROOT / "docs" / "pins" / "tips"
    out.mkdir(parents=True, exist_ok=True)
    rss = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>',
           "<title>תרגילי בוקר לשיווי משקל – עומדים על הרגליים</title>", f"<link>{HOME}</link>",
           "<description>7 תרגילי בוקר לשיווי משקל מתוך הספר עומדים על הרגליים מאת רם שמריהו מנשה</description>"]
    base = 1796000000  # תאריכים קבועים, כדי שפינטרסט לא יפרסם את אותו פין פעמיים
    for i, tip in enumerate(TIPS, 1):
        name = f"tip_{i}.jpg"
        card(i, tip, out / name)
        link = f"{HOME}subscribe/?utm_source=pinterest&utm_medium=social&utm_campaign=tip{i}"
        desc = (f"{tip[0]} – תרגיל {i} מתוך 7 תרגילי בוקר לשיווי משקל: " + "; ".join(tip[1]) +
                f". כמה? {tip[2]}. ליד כיסא יציב, בקצב שלכם. כל 7 התרגילים בקובץ PDF חינמי, מתוך הספר עומדים על הרגליים. "
                "#שיווי_משקל #מניעת_נפילות #צ׳יקונג #טאי_צ׳י #גיל_הזהב")
        rss.append(f"<item><title>{html.escape(tip[0])} – תרגיל בוקר לשיווי משקל</title><link>{html.escape(link)}</link><guid>{HOME}pins/tips/{name}</guid>"
                   f"<pubDate>{email.utils.formatdate(base + i * 86400, usegmt=True)}</pubDate><description>{html.escape(desc)}</description>"
                   f'<media:content url="{HOME}pins/tips/{name}" medium="image" type="image/jpeg"/>'
                   f'<enclosure url="{HOME}pins/tips/{name}" type="image/jpeg" length="0"/></item>')
    rss.append("</channel></rss>")
    (ROOT / "docs" / "pins_tips.xml").write_text("\n".join(rss) + "\n", encoding="utf-8")
    print("נבנו", len(TIPS), "כרטיסים ו-docs/pins_tips.xml")


if __name__ == "__main__":
    main()
