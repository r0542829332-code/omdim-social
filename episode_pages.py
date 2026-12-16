"""עמודי פרקים, פינים לפינטרסט ותגיות שיתוף - רץ ב-GitHub Actions עם Gemini (חוסך משאבים של Claude).

python episode_pages.py summarize [N]  - Gemini כותב סיכום + שאלות ותשובות לפרקים שיש להם תמלול ועוד אין סיכום (עד N בריצה)
python episode_pages.py pins           - תמונת פין לכל פרק (docs/pins/ep_<n>.jpg) + פיד RSS לפינטרסט (docs/pins.xml)

הסיכומים נשמרים ב-docs/transcripts/<guid>.summary.json, ו-transcribe.py index מכניס אותם לעמודי הפרקים.
"""
import polite  # פניות מנומסות – ראו polite.py
import books_info
import datetime, html, json, os, sys, time, urllib.request, urllib.error, email.utils
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "docs" / "transcripts"
HOME = "https://r0542829332-code.github.io/omdim-social/"
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODELS = [os.environ.get("GEMINI_MODEL", "gemini-flash-latest"), "gemini-flash-lite-latest"]


def gemini(prompt):
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseMimeType": "application/json"}}).encode()
    for model in MODELS:
        for attempt in range(2):
            try:
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=body, headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
                with polite.urlopen(req, timeout=45) as r:
                    j = json.loads(r.read())
                return json.loads(j["candidates"][0]["content"]["parts"][0]["text"])
            except Exception as e:
                print(f"Gemini ({model}) ניסיון {attempt + 1} נכשל:", str(e)[:200])
                time.sleep(5)
    return None


def cmd_summarize(n="10"):
    import transcribe
    if not KEY:
        print("אין GEMINI_API_KEY - מדלג"); return
    done = fails = 0
    for it in transcribe.items():
        txt, js = OUT / f"{it['guid']}.txt", OUT / f"{it['guid']}.summary.json"
        if js.exists() or not txt.exists():
            continue
        text = txt.read_text(encoding="utf-8")
        if len(text) < 200:  # פרקים קצרים מאוד (שער, הקדשה) - בלי סיכום
            js.write_text(json.dumps({"skip": True}, ensure_ascii=False), encoding="utf-8"); continue
        bk = books_info.get(it.get("book"))
        reader = "שאדם מבוגר היה מחפש בגוגל" if it.get("book") in (None, "omdim") else "שקורא היה מחפש בגוגל"
        prompt = (
            f"אתה עורך תוכן בעברית. לפניך תמלול של קטע מספר השמע '{bk['name']}' מאת רם שמריהו מנשה "
            f"({bk['about']}).\n"
            "החזר JSON בלבד במבנה: {\"summary\": \"3-4 משפטים פשוטים על מה הפרק\", "
            "\"points\": [\"עד 5 נקודות עיקריות או תרגילים מהפרק, כל אחת משפט קצר\"], "
            "\"faq\": [{\"q\": \"שאלה " + reader + "\", \"a\": \"תשובה של 1-2 משפטים לפי הפרק\"}] (3 שאלות), "
            "\"keywords\": \"5 מילות חיפוש מופרדות בפסיק\"}.\n"
            "כללים: עברית פשוטה, בלי הבטחות רפואיות, בלי להמציא מה שלא נאמר בפרק.\n\n"
            f"כותרת: {it['title']}\nתמלול:\n{text[:12000]}")
        res = gemini(prompt)
        if not isinstance(res, dict) or not res.get("summary"):
            print("לא התקבל סיכום עבור", it["title"], flush=True); fails += 1
            if fails >= 3:
                print("Gemini לא עונה - עוצר להיום", flush=True); break
            continue
        js.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print("סיכום:", it["title"], flush=True); done += 1
        if done >= int(n):
            break
        time.sleep(5)
    print(f"נכתבו {done} סיכומים")


def cmd_pins():
    import transcribe, content_post
    pins = ROOT / "docs" / "pins"
    pins.mkdir(exist_ok=True)
    items = []
    for it in transcribe.items():
        page = OUT / f"{it['guid']}.html"
        if not page.exists():
            continue
        num = it.get("episode") or 0
        img = pins / f"ep_{num:02d}_{it['guid'][:6]}.jpg"
        headline = it["title"].split(":", 1)[-1].strip() or it["title"]
        if not img.exists():
            content_post.card({"type": "episode", "headline": headline}, img)
        js = OUT / f"{it['guid']}.summary.json"
        summ = ""
        if js.exists():
            summ = json.loads(js.read_text(encoding="utf-8")).get("summary", "")
        bk = books_info.get(it.get("book"))
        desc = (summ or it.get("blurb") or headline) + f" | ספר השמע {bk['name']} – האזנה חינם"
        items.append((it, img.name, desc))
    e = html.escape
    rss = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>',
           "<title>ספרי השמע של רם שמריהו מנשה – קטעים</title>", f"<link>{HOME}</link>",
           "<description>קטעים מספרי השמע של רם שמריהו מנשה: עומדים על הרגליים, רפואה בבית האדם, נגע בעור, מילה שבונה ועוד</description>"]
    for it, imgname, desc in items:
        url = f"{HOME}transcripts/{it['guid']}.html"
        imgurl = f"{HOME}pins/{imgname}"
        rss.append(f"<item><title>{e(it['title'])} | {e(books_info.get(it.get('book'))['name'])}</title><link>{url}</link><guid>{url}</guid>"
                   f"<pubDate>{e(it.get('pubDate') or email.utils.formatdate())}</pubDate>"
                   f"<description>{e(desc[:480])}</description>"
                   f"<enclosure url=\"{imgurl}\" type=\"image/jpeg\" length=\"0\"/>"
                   f"<media:content url=\"{imgurl}\" medium=\"image\" type=\"image/jpeg\"/></item>")
    # החדשה הטובה של היום (16.12.2026) – פין אחד ביום, מוביל לעמוד החדשות הטובות באתר
    gn = ROOT / "docs" / "goodnews" / "news.json"
    for n in (json.loads(gn.read_text(encoding="utf-8"))[:30] if gn.exists() else []):
        url, imgurl = f"{HOME}goodnews/#{n['date']}", f"{HOME}goodnews/img/{n['date']}.jpg"
        when = email.utils.format_datetime(datetime.datetime.fromisoformat(n["date"] + "T09:00:00+00:00"))
        rss.append(f"<item><title>{e(n['title'])} | החדשה הטובה של היום</title><link>{e(url)}</link><guid>{e(url)}</guid><pubDate>{when}</pubDate>"
                   f"<description>{e((n['summary'] + ' | המקור: ' + n['source'])[:480])}</description>"
                   f"<enclosure url=\"{imgurl}\" type=\"image/jpeg\" length=\"0\"/><media:content url=\"{imgurl}\" medium=\"image\" type=\"image/jpeg\"/></item>")
    # פין לכל ספר: עטיפה שמובילה לדף המתנה (10.12.2026)
    import shutil
    covers = {"refua": ROOT / "refua" / "cover.jpg", **{p.parent.name: p for p in (ROOT / "books").glob("*/cover.jpg")}}
    for slug, cov in covers.items():
        if not cov.exists():
            continue
        bk = books_info.get(slug)
        dst = pins / f"book_{slug}.jpg"
        if not dst.exists():
            shutil.copy(cov, dst)
        url, imgurl = bk["gift"], f"{HOME}pins/{dst.name}"
        rss.append(f"<item><title>{e(bk['name'])} – ספר שמע חינם ופרקים לדוגמה במתנה</title><link>{url}</link><guid>{url}</guid>"
                   f"<pubDate>{email.utils.formatdate()}</pubDate>"
                   f"<description>{e((bk['about'] + ' האזנה חינם בספוטיפיי ובאפל, והספר המלא בבוקפוד.')[:480])}</description>"
                   f"<enclosure url=\"{imgurl}\" type=\"image/jpeg\" length=\"0\"/>"
                   f"<media:content url=\"{imgurl}\" medium=\"image\" type=\"image/jpeg\"/></item>")
    rss.append("</channel></rss>")
    (ROOT / "docs" / "pins.xml").write_text("\n".join(rss) + "\n", encoding="utf-8")
    print(f"פינים: {len(items)}")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["summarize"]
    {"summarize": cmd_summarize, "pins": cmd_pins}[cmd](*args)
