"""כתבה שבועית לאתר, שמביאה כניסות מגוגל (ביקש רם 7.12.2026).

כל שבוע: נושא אחד מהרשימה (מה שאנשים מחפשים), Gemini כותב כתבה בעברית רק מתוך קטעים מהספר
"עומדים על הרגליים" (התמלולים והסיכומים באתר) – בלי עובדות חיצוניות ובלי הבטחות רפואיות.
נשמר ב-docs/articles/<n>/index.html, עם דף מרכז docs/articles/index.html.
  python articles.py         - כתבה חדשה (אם יש נושא שעוד לא נכתב)
  python articles.py index   - בונה מחדש רק את דף המרכז
"""
import html
import json
import re
import sys
from pathlib import Path

from episode_pages import gemini

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "articles"
HOME = "https://r0542829332-code.github.io/omdim-social/"
GA = ('<script async src="https://www.googletagmanager.com/gtag/js?id=G-SBTMXW0SRL"></script><script>window.dataLayer=window.dataLayer||[];'
      'function gtag(){dataLayer.push(arguments);}gtag("js",new Date());gtag("config","G-SBTMXW0SRL");</script>')

# נושאים לפי חיפושים נפוצים; מילות המפתח עוזרות למצוא קטעים מתאימים בספר
TOPICS = [
    ("תרגילי שיווי משקל לגיל השלישי – איך מתחילים בבית", ["שיווי משקל", "עמידת העמוד", "כיסא"]),
    ("איך למנוע נפילות בבית: שינויים קטנים שעושים הבדל", ["נפילה", "בית", "תאורה", "שטיח"]),
    ("קימה מכיסא בבטחה – תרגיל פשוט לכל יום", ["קימה מכיסא", "כיסא"]),
    ("מה זה צ'יקונג ואיך הוא עוזר ליציבות", ["צ'יקונג", "צ׳יקונג", "עמידת העמוד"]),
    ("טאי צ'י למתחילים: התנועה 'ידיים כענן'", ["ידיים כענן", "טאי"]),
    ("נשימת בטן: איך לנשום נכון בזמן תרגול", ["נשימת בטן", "נשימה"]),
    ("הליכה בטוחה: איך ללכת בביטחון גם במדרכה לא ישרה", ["הליכה", "צעד", "מדרכה"]),
    ("עמידה על רגל אחת: איך להתאמן בלי לפחד", ["רגל אחת"]),
    ("מה עושים אחרי נפילה – וקמים בבטחה מהרצפה", ["נפלתי", "לקום מהרצפה", "נפילה"]),
    ("כמה פעמים בשבוע כדאי לתרגל שיווי משקל", ["פעמיים בשבוע", "מנוחה"]),
    ("העיניים ושיווי המשקל – למה המבט חשוב", ["העיניים", "מבט"]),
    ("תרגילי קרסול: עץ מתנדנד ברוח", ["עץ מתנדנד", "קרסול"]),
]


def excerpts(words, limit=6000):
    """קטעים מהתמלולים של הספר שמכילים את מילות המפתח."""
    out, total = [], 0
    for f in sorted((ROOT / "docs" / "transcripts").glob("*.txt")):
        lines = f.read_text(encoding="utf-8").splitlines()
        for i, ln in enumerate(lines):
            if any(w in ln for w in words):
                chunk = " ".join(lines[max(0, i - 2): i + 10])
                out.append(chunk)
                total += len(chunk)
                break
        if total > limit:
            break
    return "\n---\n".join(out)[:limit]


def page(n, a):
    title, desc = html.escape(a["title"]), html.escape(a["description"])
    url = f"{HOME}articles/{n}/"
    ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": a["title"], "description": a["description"],
                     "author": {"@type": "Person", "name": "רם שמריהו מנשה"}, "inLanguage": "he", "url": url}, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
{GA}
<title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:image" content="{HOME}og.jpg">
<script type="application/ld+json">{ld}</script>
<style>body{{font-family:Heebo,Arial,sans-serif;background:#f6efe1;color:#1f2a37;margin:0;line-height:1.75;font-size:18px}}
main{{max-width:720px;margin:0 auto;padding:26px 18px 50px}}h1{{color:#2d3b2f;line-height:1.3}}h2{{color:#6b4e1e;margin-top:28px}}
.cta{{background:#fff;border-radius:16px;padding:16px 20px;margin:26px 0;box-shadow:0 4px 14px #0001}}
.cta a{{display:inline-block;margin:6px 0 6px 10px;background:#2d3b2f;color:#fff;padding:10px 18px;border-radius:999px;text-decoration:none;font-weight:700}}
.note{{font-size:14px;color:#555}}</style></head><body><main>
<p class="note"><a href="../">כל הכתבות</a> · <a href="{HOME}">עומדים על הרגליים</a></p>
<h1>{title}</h1>
{a["html"]}
<div class="cta"><b>רוצים לתרגל יחד?</b><br>
<a href="{HOME}?utm_source=article&utm_medium=web&utm_campaign=a{n}">🎧 ספר השמע החינמי (48 מפגשים)</a>
<a href="{HOME}challenge/?utm_source=article&utm_medium=web&utm_campaign=a{n}">🌱 אתגר 21 יום</a>
<a href="{HOME}subscribe/?utm_source=article&utm_medium=web&utm_campaign=a{n}">🎁 7 תרגילי בוקר (PDF)</a></div>
<p class="note">הכתבה מבוססת על הספר "עומדים על הרגליים" מאת רם שמריהו מנשה. זהו מידע כללי ולא ייעוץ רפואי; מתרגלים ליד כיסא יציב, בקצב שלכם, ומתייעצים עם הרופא אם יש מצב רפואי.</p>
</main></body></html>
"""


def clean_html(s):
    """רק תגיות פשוטות מותרות בגוף הכתבה."""
    s = re.sub(r"<(script|style|iframe)[^>]*>.*?</\1>", "", s, flags=re.S | re.I)
    s = re.sub(r"<(?!/?(p|h2|ul|ol|li|b|strong|em)\b)[^>]+>", "", s)
    return s


def index():
    items = []
    for d in sorted(OUT.glob("*/meta.json"), key=lambda p: -int(p.parent.name)):
        m = json.loads(d.read_text(encoding="utf-8"))
        items.append(f'<li><a href="{d.parent.name}/">{html.escape(m["title"])}</a><br><span class="note">{html.escape(m["description"])}</span></li>')
    (OUT / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{GA}
<title>כתבות על שיווי משקל ומניעת נפילות – עומדים על הרגליים</title>
<meta name="description" content="כתבות קצרות על תרגול שיווי משקל, מניעת נפילות, צ'יקונג וטאי צ'י – מתוך הספר עומדים על הרגליים.">
<style>body{{font-family:Heebo,Arial,sans-serif;background:#f6efe1;color:#1f2a37;margin:0;line-height:1.7}}main{{max-width:720px;margin:0 auto;padding:26px 18px}}
li{{margin:12px 0}}a{{color:#1d6b4f;font-weight:700}}.note{{font-size:14px;color:#555}}</style></head><body><main>
<h1>📝 כתבות</h1><ul>{''.join(items)}</ul><p class="note"><a href="{HOME}">לדף הבית</a></p></main></body></html>
""", encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    done = {json.loads(p.read_text(encoding="utf-8"))["topic"] for p in OUT.glob("*/meta.json")}
    todo = [t for t in TOPICS if t[0] not in done]
    if not todo:
        print("כל הנושאים כבר נכתבו"); index(); return
    topic, words = todo[0]
    src = excerpts(words)
    prompt = f"""כתוב כתבה בעברית פשוטה וחמה לאתר של רם שמריהו מנשה, בנושא: "{topic}".
השתמש אך ורק במידע מהקטעים שלהלן, מתוך ספרו "עומדים על הרגליים" (ספר תרגול עדין לשיווי משקל בהשראת צ'יקונג וטאי צ'י).
אסור להוסיף עובדות, מחקרים, מספרים או טענות רפואיות שלא מופיעים בקטעים. אל תבטיח תוצאות. אל תמציא ציטוטים או עדויות.
אורך: 450–700 מילים. מבנה: פסקת פתיחה, 3–5 כותרות משנה <h2>, צעדים מעשיים ברשימה <ul> כשמתאים, ופסקת סיום.
החזר JSON: {{"title": "כותרת עד 65 תווים, עם מילות החיפוש", "description": "תיאור עד 150 תווים", "html": "גוף הכתבה ב-HTML עם <p>, <h2>, <ul>, <li>, <b> בלבד"}}
הקטעים מהספר:
{src}"""
    a = gemini(prompt)
    if not a or not a.get("html"):
        sys.exit("Gemini לא החזיר כתבה")
    a["html"] = clean_html(a["html"])
    n = max([int(p.name) for p in OUT.iterdir() if p.is_dir() and p.name.isdigit()] or [0]) + 1
    d = OUT / str(n)
    d.mkdir()
    (d / "index.html").write_text(page(n, a), encoding="utf-8")
    (d / "meta.json").write_text(json.dumps({"topic": topic, "title": a["title"], "description": a["description"]}, ensure_ascii=False), encoding="utf-8")
    index()
    print("נכתבה כתבה:", n, a["title"])


if __name__ == "__main__":
    index() if sys.argv[1:] == ["index"] else main()
