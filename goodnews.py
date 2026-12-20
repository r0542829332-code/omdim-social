"""החדשה הטובה של היום - תוכן אחד ביום בכל הנכסים של רם (ביקש רם 5.12.2026, הורחב לכל הנכסים 16.12.2026 – ראו plan.py).
  python goodnews.py make     - בוחר ידיעה, כותב ומכין תמונות לתיקייה out/ (בלי פרסום)
  python goodnews.py publish  - מפרסם. רשת שכבר קיבלה את הידיעה היום לא תקבל אותה שוב, ולכן בטוח להריץ פעמיים.
Gemini בוחר מפידי חדשות (RSS) עד 3 ידיעות חיוביות בפנייה אחת: אחת להיום, והשאר רזרבה ליום שבו המכסה של Gemini נגמרה.
כללים: רק מקורות אמינים, בלי פוליטיקה ובלי מלחמה, בלי להעתיק טקסט או תמונות מהכתבה, בלי כפילויות.
"""
import polite  # פניות מנומסות – ראו polite.py
import datetime, html, json, os, re, subprocess, sys, time, urllib.parse, urllib.request, urllib.error
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import networks, plan, post, utm

ROOT = Path(__file__).parent
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
TRUSTED = ("ynet.co.il", "mako.co.il", "haaretz.co.il", "maariv.co.il", "israelhayom.co.il", "walla.co.il", "kan.org.il",
           "n12.co.il", "calcalist.co.il", "globes.co.il", "themarker.com", "timesofisrael.com", "jpost.com", "i24news.tv",
           "gov.il", "ac.il", "technion.ac.il", "weizmann.ac.il", "huji.ac.il", "tau.ac.il", "bgu.ac.il", "biu.ac.il",
           "haifa.ac.il", "sheba.co.il", "hadassah.org.il", "clalit.co.il", "maccabi4u.co.il", "ice.co.il", "geektime.co.il",
           "nocamels.com", "israel21c.org", "davar1.co.il", "kikar.co.il", "srugim.co.il", "news1.co.il", "bhol.co.il")


def gemini(prompt, search=True):
    b = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.5}}
    if search:
        b["tools"] = [{"google_search": {}}]
    body = json.dumps(b).encode()
    for model in ("gemini-flash-latest", "gemini-flash-lite-latest"):
        for attempt in range(3):
            try:
                req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                             data=body, headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
                with polite.urlopen(req, timeout=120) as r:
                    j = json.loads(r.read())
                c = j["candidates"][0]
                txt = "".join(p.get("text", "") for p in c["content"]["parts"])
                links = [g["web"]["uri"] for g in c.get("groundingMetadata", {}).get("groundingChunks", []) if "web" in g]
                return txt, links
            except Exception as e:
                detail = ""
                if hasattr(e, "read"):
                    try:
                        detail = e.read().decode("utf-8", "ignore")[:400]
                    except Exception:
                        pass
                print(f"Gemini ({model}) נכשל:", str(e)[:200], detail, flush=True)
                if "429" in str(e) and "PerDay" not in detail and attempt == 0:
                    time.sleep(65)  # מגבלה לדקה – מחכים דקה פעם אחת ומנסים שוב
                    continue
                if "429" in str(e):
                    break  # המכסה נגמרה - לא מציפים את השירות בניסיונות חוזרים, עוברים למודל הבא
                time.sleep(45 * (attempt + 1))  # עומס רגעי - מחכים יותר בכל ניסיון
    return None, []


# geektime ו-israel21c חוסמים פניות אוטומטיות (403) – מכבדים את זה ולא פונים אליהם
RSS = ("https://www.ynet.co.il/Integration/StoryRss2.xml", "https://www.maariv.co.il/Rss/RssChadashot", "https://www.srugim.co.il/feed")


def rss_items(used):
    """ידיעות מ-48 השעות האחרונות מאתרי חדשות אמינים (בלי חיפוש בגוגל, שיש לו מכסה נפרדת וקטנה)."""
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    now = datetime.datetime.now(datetime.timezone.utc)
    items = []
    for u in RSS:
        n = 0
        try:
            with polite.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                root = ET.fromstring(r.read())
        except Exception as e:
            print("RSS נכשל:", u, str(e)[:80]); continue
        for it in root.iter("item"):
            link = (it.findtext("link") or "").strip()
            title = re.sub(r"<[^>]+>", "", it.findtext("title") or "").strip()
            desc = re.sub(r"<[^>]+>|\s+", " ", it.findtext("description") or "").strip()[:300]
            try:
                age = now - parsedate_to_datetime(it.findtext("pubDate") or "")
            except Exception:
                continue
            if link and title and age < datetime.timedelta(hours=48) and trusted(link) and link not in used and n < 40:
                n += 1
                items.append({"title": title, "desc": desc, "url": link})
    print("ידיעות מ-RSS:", len(items))
    return items


def resolve(url):
    """קישורי הגראונדינג של גוגל מפנים דרך כתובת ביניים - מגיעים לכתובת האמיתית."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}, method="HEAD")
        with polite.urlopen(req, timeout=20) as r:
            return r.geturl()
    except Exception:
        try:
            with polite.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
                return r.geturl()
        except Exception:
            return url


def trusted(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    return any(host == d or host.endswith("." + d) for d in TRUSTED)


NETS = ("facebook", "instagram", "threads", "telegram", "youtube", "site")
SITE = "https://r0542829332-code.github.io/omdim-social/goodnews/"
FOOT = "רם מנשה – ספרים, הרצאות ומוצרי אלוורה"
TAGS = "#חדשות_טובות #ישראל #אופטימיות"
NEWS = ROOT / "docs" / "goodnews" / "news.json"
DARK, BROWN = (40, 20, 5), (90, 40, 10)


def _canvas(W, H):
    im = Image.composite(Image.new("RGB", (W, H), (255, 160, 90)), Image.new("RGB", (W, H), (255, 214, 120)),
                         Image.linear_gradient("L").resize((W, H)))
    return im, ImageDraw.Draw(im)


def _font(size):
    return ImageFont.truetype(str(post.FONT), size, layout_engine=ImageFont.Layout.BASIC)


def _lines(d, lines, f, W, y, fill, step):
    from bidi.algorithm import get_display
    for l in lines:
        l = get_display(l)
        d.text(((W - d.textlength(l, font=f)) / 2, y), l, font=f, fill=fill)
        y += step
    return y


def card(title, out):
    W = H = 1080
    im, d = _canvas(W, H)
    _lines(d, ["החדשה הטובה של היום"], _font(64), W, 150, BROWN, 0)
    lines = post.wrap_rtl(d, title, _font(70), W - 160)[:5]
    _lines(d, lines, _font(70), W, 480 - len(lines) * 45, DARK, 100)
    _lines(d, [FOOT], _font(36), W, 960, BROWN, 0)
    im.save(out, quality=90)


def video(item, out):
    """סרטון קצר ליוטיוב (24 שניות): כותרת, ואחריה הסיכום במילים שלנו. צליל רקע רך שנוצר כאן – בלי מוזיקה מוגנת."""
    W, H = 1080, 1920
    a, b = post.OUT / "gn_a.png", post.OUT / "gn_b.png"
    im, d = _canvas(W, H)
    _lines(d, ["החדשה הטובה", "של היום"], _font(96), W, 420, BROWN, 120)
    lines = post.wrap_rtl(d, item["title"], _font(92), W - 160)[:6]
    _lines(d, lines, _font(92), W, 1000 - len(lines) * 30, DARK, 125)
    _lines(d, [FOOT], _font(38), W, 1640, BROWN, 0)
    im.save(a)
    im, d = _canvas(W, H)
    size = 64
    while len(post.wrap_rtl(d, item["summary"], _font(size), W - 160)) * size * 1.5 > 1080 and size > 40:
        size -= 4
    y = _lines(d, post.wrap_rtl(d, item["title"], _font(60), W - 160)[:3], _font(60), W, 260, BROWN, 84)
    _lines(d, post.wrap_rtl(d, item["summary"], _font(size), W - 160), _font(size), W, y + 70, DARK, int(size * 1.5))
    _lines(d, ["המקור: " + item["source"] + " – הקישור בתיאור"], _font(42), W, 1640, BROWN, 0)
    im.save(b)
    pad = "0.05*(sin(2*PI*261.6*t)+sin(2*PI*329.6*t)+sin(2*PI*392*t)+0.6*sin(2*PI*130.8*t))*(0.7+0.3*sin(2*PI*0.125*t))"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", "8", "-i", str(a), "-loop", "1", "-t", "17", "-i", str(b),
                    "-f", "lavfi", "-t", "24", "-i", f"aevalsrc='{pad}':s=44100",
                    "-filter_complex", "[0:v]fps=30,format=yuv420p[x];[1:v]fps=30,format=yuv420p[y];[x][y]xfade=duration=1:offset=7[v];"
                    "[2:a]afade=t=in:d=2,afade=t=out:st=21:d=3[s]", "-map", "[v]", "-map", "[s]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k", "-t", "24",
                    "-movflags", "+faststart", str(out)], check=True)


def site(item):
    """עמוד "חדשות טובות מישראל" באתר + רשימה (news.json) שממנה נבנה גם הפין לפינטרסט (episode_pages.py)."""
    NEWS.parent.mkdir(parents=True, exist_ok=True)
    news = json.loads(NEWS.read_text(encoding="utf-8")) if NEWS.exists() else []
    if not any(n["url"] == item["url"] for n in news):
        (NEWS.parent / "img").mkdir(exist_ok=True)
        card(item["title"], NEWS.parent / "img" / f"{item['date']}.jpg")
        news.insert(0, item)
    NEWS.write_text(json.dumps(news[:365], ensure_ascii=False, indent=1), encoding="utf-8")
    render()
    return "goodnews/"


CSS = """body{font-family:Heebo,Arial,sans-serif;background:#fff6e2;color:#2b1a08;margin:0;line-height:1.7;font-size:18px}
header{background:linear-gradient(#ffd678,#ffa05a);padding:36px 18px;text-align:center}h1{margin:0;font-size:34px;line-height:1.25}header p{margin:6px 0 0}
main{max-width:720px;margin:0 auto;padding:10px 18px 50px}article{padding:20px 0;border-bottom:1px solid #ecd9b4}h2{margin:2px 0 6px;font-size:24px;line-height:1.3}article p{margin:0 0 6px}
h2 a{color:inherit;text-decoration:none}h2 a:hover{text-decoration:underline}time,.src,.note{font-size:15px;color:#6b4e1e}a{color:#8a3d05;font-weight:700}
.share{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px;align-items:center}.share b{font-size:15px;color:#6b4e1e}
.share a,.share button{font:700 15px/1 Heebo,Arial,sans-serif;min-height:44px;padding:0 15px;border-radius:22px;border:0;display:inline-flex;align-items:center;color:#fff;background:#6b4e1e;text-decoration:none;cursor:pointer}
.share .w{background:#0b7a3b}.share .f{background:#1461c9}.share .t{background:#15719f}.share .x{background:#222}.share .n{background:#b3470a}.share [hidden]{display:none}
.share a:focus-visible,.share button:focus-visible{outline:3px solid #2b1a08;outline-offset:2px}"""
# שיתוף: קישורים רגילים לדפי השיתוף הרשמיים, בלי קוד מעקב של הרשתות. המבקר הוא זה שמשתף, מהחשבון שלו.
JS = """document.querySelectorAll(".share").forEach(function(s){var n=s.querySelector(".n"),c=s.querySelector(".c"),u=s.dataset.u,t=s.dataset.t;
function ev(m){try{gtag("event","share",{method:m,content_type:"goodnews",item_id:s.dataset.d,transport_type:"beacon"})}catch(e){}}
if(navigator.share){n.hidden=false;n.onclick=function(){ev("native");navigator.share({title:t,text:t,url:u+"native"}).catch(function(){})}}
c.onclick=function(){var l=u+"copy",ok=function(){ev("copy");c.textContent="הקישור הועתק ✓";setTimeout(function(){c.textContent="העתקת קישור"},2500)};
var old=function(){var i=document.createElement("textarea");i.value=l;document.body.appendChild(i);i.select();var r=document.execCommand("copy");i.remove();if(r)ok()};
if(navigator.clipboard)navigator.clipboard.writeText(l).then(ok,old);else old()};
s.querySelectorAll("a").forEach(function(a){a.addEventListener("click",function(){ev(a.dataset.m)})})});"""


def share(n):
    """שורת כפתורי שיתוף לידיעה אחת. הקישור מוביל לעמוד של הידיעה, ולכן מופיעות הכותרת והתמונה שלה."""
    e, q = html.escape, lambda t: urllib.parse.quote(t, safe="")
    base = f"{SITE}{n['date']}/?utm_medium=share&utm_campaign=goodnews&utm_source="
    t = "☀️ חדשה טובה: " + n["title"]
    links = (("w", "whatsapp", "וואטסאפ", f"https://wa.me/?text={q(t + chr(10) + base + 'whatsapp')}"),
             ("f", "facebook", "פייסבוק", f"https://www.facebook.com/sharer/sharer.php?u={q(base + 'facebook')}"),
             ("t", "telegram", "טלגרם", f"https://t.me/share/url?url={q(base + 'telegram')}&text={q(t)}"),
             ("x", "x", "X", f"https://twitter.com/intent/tweet?text={q(t)}&url={q(base + 'x')}"))
    return (f'<div class="share" role="group" aria-label="שיתוף הידיעה" data-u="{e(base)}" data-t="{e(t)}" data-d="{n["date"]}"><b>שתפו:</b>'
            '<button type="button" class="n" hidden>שיתוף…</button>'
            + "".join(f'<a class="{c}" data-m="{m}" href="{e(u)}" target="_blank" rel="noopener" aria-label="שיתוף ב{name}">{name}</a>' for c, m, name, u in links)
            + '<button type="button" class="c" aria-live="polite">העתקת קישור</button></div>')


def _page(title, desc, url, img, head, body):
    e = html.escape
    return f"""<!DOCTYPE html>
<html lang="he" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-SBTMXW0SRL"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config","G-SBTMXW0SRL");</script>
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{url}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{img}"><meta property="og:image:width" content="1080"><meta property="og:image:height" content="1080"><meta property="og:locale" content="he_IL"><meta name="twitter:card" content="summary_large_image">
<style>{CSS}</style></head><body>
<header>{head}</header><main>{body}
<p class="note">הסיכומים נכתבים בעזרת בינה מלאכותית, ותמיד עם קישור לידיעה המקורית. <a href="{SITE.replace('goodnews/', 'links/')}">ספרים, ספרי שמע ועוד מרם שמריהו מנשה</a></p></main><script>{JS}</script></body></html>
"""


def render():
    """בונה את העמוד הראשי ועמוד לכל ידיעה (goodnews/<תאריך>/) מתוך news.json."""
    e = html.escape
    news = json.loads(NEWS.read_text(encoding="utf-8"))

    def art(n, tag="h2", link=True):
        t = f'<a href="{n["date"]}/">{e(n["title"])}</a>' if link else e(n["title"])
        return (f'<article id="{n["date"]}"><time datetime="{n["date"]}">{".".join(str(int(x)) for x in reversed(n["date"].split("-")))}</time>'
                f'<{tag}>{t}</{tag}><p>{e(n["summary"])}</p><p class="src">המקור: <a href="{e(n["url"])}" rel="noopener">{e(n["source"])}</a></p>{share(n)}</article>')
    (NEWS.parent / "index.html").write_text(_page(
        "חדשות טובות מישראל – חדשה טובה אחת בכל יום", "חדשה טובה אחת מישראל בכל יום: מדע, קהילה, תרבות, טבע וספורט, עם קישור למקור. מאת רם שמריהו מנשה.",
        SITE, f"{SITE}img/{news[0]['date']}.jpg", "<h1>☀️ חדשות טובות מישראל</h1><p>חדשה טובה אחת בכל יום</p>", "".join(art(n) for n in news[:90])), encoding="utf-8")
    for n in news:
        d = NEWS.parent / n["date"]
        d.mkdir(exist_ok=True)
        (d / "index.html").write_text(_page(
            n["title"] + " | חדשות טובות מישראל", n["summary"], f"{SITE}{n['date']}/", f"{SITE}img/{n['date']}.jpg",
            "<p>☀️ החדשה הטובה</p>", art(n, "h1", False) + '<p><a href="../">לכל החדשות הטובות</a></p>'), encoding="utf-8")


RULES = ("אסור: פוליטיקה, בחירות, ממשלה, מלחמה, צבא, ביטחון, פיגועים, חטופים, תאונות, מוות, מחלות קשות, פשע, מחלוקות דתיות, רכילות, פרסומת למוצר.\n"
         "הידיעה חייבת להיות על ישראל או על ישראלים. לא חדשות מהעולם.\n"
         "אל תמציא שום פרט, ואל תציג דבר שתלוי בתנאי כאילו הוא ודאי. הכותרת חייבת להתאים בדיוק לידיעה.\n")


def parse(txt, links, used, allowed=None):
    """תשובת Gemini → רשימת ידיעות תקינות עם מקור אמין בלבד."""
    m = re.search(r"\[.*\]|\{.*\}", txt or "", re.S)
    try:
        got = json.loads(m.group(0))
    except Exception:
        return []
    out = []
    for it in got if isinstance(got, list) else [got]:
        if not (isinstance(it, dict) and it.get("title") and it.get("summary") and it.get("source_url")):
            continue
        url = it["source_url"].strip()
        if allowed is not None:  # מרשימת ה-RSS: הכתובת חייבת להופיע בה בדיוק
            real = url if url in allowed else None
        else:
            real = next((u for u in (resolve(c) for c in [url] + links if c) if trusted(u)), None)
        if real and real not in used and all(real != o["url"] for o in out):
            out.append({"title": it["title"].strip(), "summary": it["summary"].strip(),
                        "source": (it.get("source_name") or urllib.parse.urlparse(real).netloc).strip(), "url": real})
    return out


def alive(url):
    """בדיקה לפני פרסום (ביקש רם 20.12.2026): הכתבה המקורית באמת קיימת ונפתחת. פנייה אחת, מנומסת, בלי ניסיונות חוזרים."""
    try:
        with polite.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as r:
            ok = r.status < 400 and trusted(r.geturl())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):  # האתר חוסם פניות אוטומטיות: מכבדים, והכתובת כבר באה מה-RSS של האתר עצמו
            print("האתר לא מאפשר בדיקה אוטומטית, הכתובת מה-RSS שלו:", url, e.code)
            return True
        print("המקור לא נפתח, מדלגים על הידיעה:", url, e.code)
        return False
    except Exception as e:
        print("המקור לא נפתח, מדלגים על הידיעה:", url, str(e)[:80])
        return False
    if not ok:
        print("המקור לא עבר בדיקה, מדלגים:", url)
    return ok


def choose(state):
    """הידיעה של היום: פנייה אחת ל-Gemini. אם המכסה נגמרה – ידיעת רזרבה מאתמול/שלשום."""
    used = state.get("goodnews", [])[-200:]
    shape = ("{\"title\": \"כותרת קצרה ומעוררת חיוך בעברית, עד 9 מילים\", \"summary\": \"2-3 משפטים בעברית פשוטה, במילים שלך, מה קרה ולמה זה משמח\", "
             "\"source_name\": \"שם האתר\", \"source_url\": \"כתובת הידיעה\"}")
    topics = ("הישג רפואי או מדעי, המצאה, התנדבות ועזרה לזולת, הצלחה של אדם פרטי, קהילה, טבע, חקלאות, ספורט (ניצחון אישי) או תרבות.\n")
    items, found = rss_items(used), []
    if items:
        txt, _ = gemini("לפניך רשימת ידיעות מישראל מ-48 השעות האחרונות. בחר עד 3 ידיעות חיוביות ומחממות לב, מהטובה ביותר והלאה: " + topics + RULES
                        + "כתוב רק לפי מה שמופיע בכותרת ובתקציר. אם אין ידיעה מתאימה החזר []. את source_url העתק בדיוק כפי שהוא ברשימה.\n"
                        f"החזר רק מערך JSON, כל איבר במבנה: {shape}\n\n" + json.dumps(items, ensure_ascii=False), search=False)
        found = parse(txt, [], used, {i["url"] for i in items})
    limit = (plan.now().date() - datetime.timedelta(days=2)).isoformat()
    spare = [r for r in state.get("goodnews_spare", []) if r["date"] >= limit and r["url"] not in used]
    if not found and spare:
        print("משתמש בידיעת רזרבה")
        found, spare = spare[:1], spare[1:]
    if not found:
        txt, links = gemini("חפש בגוגל חדשות מישראל מ-48 השעות האחרונות ובחר ידיעה חיובית ומחממת לב אחת: " + topics + RULES
                            + "רק ממקור חדשות ישראלי מוכר או אתר רשמי (אוניברסיטה, בית חולים, gov.il).\n"
                            f"אל תבחר ידיעה שכבר פורסמה: {', '.join(used[-30:]) or 'אין'}.\nהחזר רק JSON במבנה: {shape}")
        found = parse(txt, links, used)[:1]
    found = [f for f in found if alive(f["url"])]
    if not found:
        return None
    item = dict(found[0], date=plan.today())
    state["goodnews_spare"] = [dict(r, date=plan.today()) for r in found[1:]] + [r for r in spare if r["url"] != item["url"]]
    return item


def send(net, item):
    title, summary = item["title"], item["summary"]
    head, src = "☀️ החדשה הטובה של היום", f"📰 המקור: {item['source']} – {item['url']}"
    img = f"{post.PUBLIC_BASE}/goodnews_{item['date']}.jpg"
    page = "☀️ כל החדשות הטובות: " + utm.tag(SITE, net, "goodnews")
    body = f"{head}\n\n{title}\n\n{summary}"
    if net == "facebook":
        return networks.facebook(img, f"{body}\n\n{src}\n\n{page}\n\n{TAGS}")
    if net == "instagram":
        # באינסטגרם קישור בכיתוב לא לחיץ: מפנים לעמוד החדשות הטובות, ושם הקישור למקור
        return networks.instagram(img, f"{body}\n\n📰 המקור: {item['source']} – הקישור לכתבה בעמוד החדשות הטובות (קישור בפרופיל)\n\n{TAGS}")
    if net == "threads":
        # Threads דורש קישור בלי אותיות בעברית. קישור ארוך מדי – מפנים לעמוד שלנו, ושם הקישור למקור
        link = urllib.parse.quote(item["url"], safe=":/?&=#%+,;@")
        return networks.threads(body, f"📰 {item['source']}: {link if len(link) <= 260 else utm.tag(SITE, net, 'goodnews')}")
    if net == "telegram":
        return networks.telegram(post.OUT / f"goodnews_{item['date']}.jpg", body, f"{src}\n\n{page}\n\n{TAGS}")
    if net == "youtube":
        return post.post_youtube(post.OUT / "goodnews.mp4", title, f"{body}\n\n{src}\n\n{page}\n\n{TAGS}",
                                 yt_title=networks.cut(title, 60) + " | החדשה הטובה של היום #Shorts",
                                 tags=["חדשות טובות", "ישראל", "אופטימיות", "החדשה הטובה של היום"])
    return site(item)


def targets():
    r = networks.available()
    if post.YT_CLIENT_ID and post.YT_CLIENT_SECRET and post.YT_REFRESH:
        r.append("youtube")
    return r + ["site"]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "make"
    if mode == "site":  # בנייה מחדש של עמודי האתר בלבד
        return render()
    state = post.load_state()
    day = state.get("goodnews_day", {})
    if day.get("item", {}).get("date") != plan.today():
        day = {}
    if state.get("goodnews_last") == plan.today():
        print("החדשה של היום כבר פורסמה"); return
    if not day:
        if mode == "publish":
            sys.exit("אין ידיעה מוכנה להיום")
        item = choose(state)
        if not item:
            sys.exit("לא נמצאה היום ידיעה מתאימה ממקור אמין (או שהמכסה של Gemini נגמרה) – יהיה ניסיון נוסף בהמשך היום")
        day = state["goodnews_day"] = {"item": item, "done": []}
        state.setdefault("goodnews", []).append(item["url"])
        post.save_state(state)
    item = day["item"]
    print("הידיעה:", item["title"], "|", item["summary"], "|", item["url"])
    if mode != "publish":
        post.OUT.mkdir(exist_ok=True)
        card(item["title"], post.OUT / f"goodnews_{item['date']}.jpg")
        video(item, post.OUT / "goodnews.mp4")
        return
    errors = []
    for net in targets():
        if net in day["done"]:
            continue
        try:
            pid = send(net, item)
            day["done"].append(net)
            print(f"פורסם ב-{net}:", pid, flush=True)
        except Exception as e:
            errors.append(f"{net}: {e}")
            print("שגיאה:", errors[-1], flush=True)
        plan.log(state, "goodnews", item["title"], day["done"], [x.split(":")[0] for x in errors])
        post.save_state(state)
    if errors:
        sys.exit("\n".join(errors))
    state["goodnews_last"] = plan.today()
    post.save_state(state)


if __name__ == "__main__":
    main()
