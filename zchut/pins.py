"""פינים לפינטרסט ל"זכות, לא בושה": תמונה לכל פרק + פיד RSS (docs/pins_zchut.xml) שמוביל לפרק בספר החינמי."""
import email.utils, html, re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

D = Path(__file__).parent
ROOT = D.parent
sys.path.insert(0, str(ROOT))
import post
from bidi.algorithm import get_display

HOME = "https://r0542829332-code.github.io/omdim-social/"


def card(title, sub, out):
    W, H = 1000, 1500
    im = Image.new("RGB", (W, H), (34, 74, 92))
    top = Image.new("RGB", (W, H), (78, 140, 150))
    im = Image.composite(top, im, Image.linear_gradient("L").resize((W, H)))
    d = ImageDraw.Draw(im)
    f1 = ImageFont.truetype(str(post.FONT), 54, layout_engine=ImageFont.Layout.BASIC)
    f2 = ImageFont.truetype(str(post.FONT), 76, layout_engine=ImageFont.Layout.BASIC)
    f3 = ImageFont.truetype(str(post.FONT), 40, layout_engine=ImageFont.Layout.BASIC)
    def center(t, f, y, fill):
        t = get_display(t); w = d.textlength(t, font=f); d.text(((W - w) / 2, y), t, font=f, fill=fill)
    center("זכות, לא בושה", f1, 140, (242, 182, 50))
    center("המדריך הפשוט לסל שיקום", f3, 215, (230, 240, 240))
    lines = post.wrap_rtl(d, title, f2, W - 140)[:6]
    y = 700 - len(lines) * 55
    for l in lines:
        center(l, f2, y, (255, 255, 255)); y += 110
    if sub:
        center(sub, f3, y + 30, (242, 182, 50))
    center("לקריאה חינם · רם שמריהו מנשה", f3, 1360, (230, 240, 240))
    im.save(out, quality=88)


def main():
    src = (D / "content.txt").read_text(encoding="utf-8").split("\n## מקורות")[0]
    titles = [l[2:].strip() for l in src.splitlines() if l.startswith("# ")]
    pins = ROOT / "docs" / "pins"; pins.mkdir(exist_ok=True)
    items = []
    for n, t in enumerate(titles, 1):
        m = re.match(r"(פרק \d+):\s*(.+)", t)
        head, sub = (m.group(2), m.group(1)) if m else (t, "")
        img = pins / f"zchut_{n:02d}.jpg"
        if not img.exists():
            card(head, sub, img)
        items.append((n, t, img.name))
    e = html.escape
    rss = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>',
           "<title>זכות, לא בושה – המדריך הפשוט לסל שיקום</title>", f"<link>{HOME}zchut/</link>", "<description>פרקים מהספר</description>"]
    for n, t, im in items:
        url = f"{HOME}zchut/#c{n}"
        rss.append(f"<item><title>{e(t)} | זכות, לא בושה – סל שיקום</title><link>{url}</link><guid>{url}</guid>"
                   f"<pubDate>{email.utils.formatdate(1796000000 + n * 3600, usegmt=True)}</pubDate>"
                   f"<description>{e(t)} – מתוך המדריך הפשוט לסל שיקום של משרד הבריאות. לקריאה חינם.</description>"
                   f"<enclosure url=\"{HOME}pins/{im}\" type=\"image/jpeg\" length=\"0\"/><media:content url=\"{HOME}pins/{im}\" medium=\"image\"/></item>")
    rss.append("</channel></rss>")
    (ROOT / "docs" / "pins_zchut.xml").write_text("\n".join(rss) + "\n", encoding="utf-8")
    print("פינים לזכות לא בושה:", len(items))


if __name__ == "__main__":
    main()
