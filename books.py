"""עמוד לכל ספר של רם בבוקפוד + דף מרכז docs/books/. הנתונים ב-books.json (נאספו מעמוד הסופר בבוקפוד)."""
import html, json
from pathlib import Path
ROOT = Path(__file__).parent
HOME = "https://r0542829332-code.github.io/omdim-social/"
GA = '<script async src="https://www.googletagmanager.com/gtag/js?id=G-SBTMXW0SRL"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag("js",new Date());gtag("config","G-SBTMXW0SRL");</script>'
CSS = ("body{margin:0;font-family:Heebo,Arial,sans-serif;background:#f7f4ee;color:#1f2a24;line-height:1.7;font-size:18px}"
       ".wrap{max-width:900px;margin:0 auto;padding:24px 16px 60px}a{color:#2f6b4f}h1{font-size:30px;line-height:1.25}"
       ".book{display:grid;grid-template-columns:minmax(0,260px) minmax(0,1fr);gap:28px;align-items:start}"
       ".book img{width:100%;border-radius:8px;box-shadow:0 6px 20px rgba(0,0,0,.18)}"
       ".buy{display:inline-block;background:#2f6b4f;color:#fff;text-decoration:none;padding:12px 26px;border-radius:999px;font-weight:600;margin:10px 0}"
       ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:18px;list-style:none;padding:0}"
       ".grid a{text-decoration:none;color:inherit}.grid img{width:100%;aspect-ratio:2/3;object-fit:cover;border-radius:6px;box-shadow:0 3px 10px rgba(0,0,0,.15)}"
       ".grid span{display:block;font-weight:600;font-size:16px;margin-top:6px}.note{color:#5b6b61;font-size:15px}"
       "@media(max-width:620px){.book{grid-template-columns:minmax(0,1fr)}.book img{max-width:240px}}")
e = html.escape
NEWS = '<p style="background:#fff3d6;border:2px solid #f2b632;border-radius:12px;padding:12px 16px;margin:18px 0"><b>📩 רוצים לקבל את המפגשים החדשים במייל?</b> פעם בשבוע, בלי ספאם, אפשר להסיר בכל רגע. <a href="mailto:r0542829332@gmail.com?subject=%D7%94%D7%A8%D7%A9%D7%9E%D7%94%20%D7%9C%D7%A2%D7%93%D7%9B%D7%95%D7%A0%D7%99%D7%9D%20%E2%80%93%20%D7%A2%D7%95%D7%9E%D7%93%D7%99%D7%9D%20%D7%A2%D7%9C%20%D7%94%D7%A8%D7%92%D7%9C%D7%99%D7%99%D7%9D&body=%D7%90%D7%A0%D7%99%20%D7%A8%D7%95%D7%A6%D7%94%20%D7%9C%D7%A7%D7%91%D7%9C%20%D7%A2%D7%93%D7%9B%D7%95%D7%A0%D7%99%D7%9D%20%D7%A2%D7%9C%20%D7%9E%D7%A4%D7%92%D7%A9%D7%99%D7%9D%20%D7%97%D7%93%D7%A9%D7%99%D7%9D."><b>להרשמה בלחיצה</b></a></p>'


def page(title, desc, canon, img, body, ld):
    return (f'<!DOCTYPE html>\n<html lang="he" dir="rtl"><head>{GA}<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{canon}">'
            f'<meta property="og:type" content="book"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">'
            f'<meta property="og:url" content="{canon}"><meta property="og:image" content="{e(img)}"><meta property="og:locale" content="he_IL"><meta name="twitter:card" content="summary_large_image">'
            f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}</script><style>{CSS}</style></head>'
            f'<body><div class="wrap">{body}{NEWS}<p class="note"><a href="{HOME}books/">לכל הספרים</a> · <a href="{HOME}">לדף הבית</a> · <a href="{HOME}links/">כל הקישורים</a></p></div>'
            '<script>document.querySelectorAll("a.buy").forEach(a=>a.addEventListener("click",()=>{try{gtag("event","bookpod_click",{book:a.dataset.b,transport_type:"beacon"})}catch(e){}}))</script></body></html>\n')


def main():
    books = json.loads((ROOT / "books.json").read_text(encoding="utf-8"))
    out = ROOT / "docs" / "books"
    out.mkdir(parents=True, exist_ok=True)
    author = {"@type": "Person", "name": "רם שמריהו מנשה", "url": HOME}
    cards = []
    for b in books:
        bid = b["u"].rsplit("-", 1)[-1]
        buy = "https://bookpod.co.il/book/" + b["u"]
        canon = f"{HOME}books/{bid}/"
        desc = b["d"].rstrip("…").rstrip(",. ") + "…" if b["d"].endswith("…") else b["d"]
        extra = ""
        if bid == "34836":
            extra = f'<p>🎧 גם כספר שמע בחינם: <a href="https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob">בספוטיפיי</a> · <a href="{HOME}transcripts/">כל הפרקים באתר</a></p>'
        body = (f'<div class="book"><img src="{e(b["img"])}" alt="כריכת הספר {e(b["t"])}" loading="lazy">'
                f'<div><h1>{e(b["t"])}</h1><p class="note">מאת רם שמריהו מנשה · יצא לאור בבוקפוד</p><p>{e(desc)}</p>'
                f'<a class="buy" data-b="{e(b["t"])}" href="{e(buy)}">לפרטים ולרכישה בבוקפוד</a>{extra}</div></div>')
        ld = {"@context": "https://schema.org", "@type": "Book", "name": b["t"], "author": author, "inLanguage": "he",
              "image": b["img"], "url": canon, "description": desc, "publisher": {"@type": "Organization", "name": "BookPod"},
              "offers": {"@type": "Offer", "url": buy, "priceCurrency": "ILS", "availability": "https://schema.org/InStock"}}
        (out / bid).mkdir(exist_ok=True)
        (out / bid / "index.html").write_text(page(f"{b['t']} – ספר מאת רם שמריהו מנשה", desc[:300], canon, b["img"], body, ld), encoding="utf-8")
        cards.append(f'<li><a href="{bid}/"><img src="{e(b["img"])}" alt="" loading="lazy"><span>{e(b["t"])}</span></a></li>')
    # הספר באנגלית (רם הוא המו"ל) - עמוד משלו ב-books/dinah/
    cards.append('<li><a href="dinah/"><img src="dinah/cover.jpg" alt="" loading="lazy"><span>The Daughters of Dinah (English)</span></a></li>')
    body = ('<h1>הספרים של רם שמריהו מנשה</h1><p>ספרי הדרכה, בריאות, כתיבה עם בינה מלאכותית, שירה וחברה – כולם בהדפסה לפי דרישה בבוקפוד, '
            'ורובם גם בגרסה דיגיטלית.</p><ul class="grid">' + "".join(cards) + "</ul>"
            f'<p>✍️ רוצים להוציא ספר משלכם? <a href="{HOME}book-production/">ליווי בהפקת ספר</a></p>')
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "הספרים של רם שמריהו מנשה", "url": f"{HOME}books/", "author": author}
    (out / "index.html").write_text(page("הספרים של רם שמריהו מנשה – כל הספרים בבוקפוד", "כל הספרים של רם שמריהו מנשה: הדרכה, בריאות, כתיבה עם AI, שירה וחברה. לרכישה בבוקפוד.",
                                         f"{HOME}books/", f"{HOME}og.jpg", body, ld), encoding="utf-8")
    print("ספרים:", len(books))


if __name__ == "__main__":
    main()


def pins_feed():
    """פיד RSS לפינטרסט: פין לכל ספר (לוח "ספרים של רם מנשה")."""
    import email.utils
    books = json.loads((ROOT / "books.json").read_text(encoding="utf-8"))
    rss = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>',
           "<title>הספרים של רם שמריהו מנשה</title>", f"<link>{HOME}books/</link>", "<description>ספרים בבוקפוד</description>"]
    for n, b in enumerate(books):
        bid = b["u"].rsplit("-", 1)[-1]
        url = f"{HOME}books/{bid}/"
        rss.append(f"<item><title>{e(b['t'])} – ספר מאת רם שמריהו מנשה</title><link>{url}</link><guid>{url}</guid>"
                   f"<pubDate>{email.utils.formatdate(1796000000 - n * 86400, usegmt=True)}</pubDate>"
                   f"<description>{e(b['d'][:450])}</description>"
                   f"<enclosure url=\"{e(b['img'])}\" type=\"image/png\" length=\"0\"/><media:content url=\"{e(b['img'])}\" medium=\"image\"/></item>")
    rss.append("</channel></rss>")
    (ROOT / "docs" / "pins_books.xml").write_text("\n".join(rss) + "\n", encoding="utf-8")


if __name__ == "__main__" and True:
    pins_feed()
