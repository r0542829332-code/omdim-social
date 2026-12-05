"""החדשה הטובה של היום - פוסט אחד בבוקר בעמוד הפייסבוק של רם (ביקש רם 5.12.2026).
Gemini מחפש בגוגל ידיעה חיובית אחת מישראל מ-24-48 השעות האחרונות, כותב סיכום קצר במילים שלו + קישור למקור.
כללים: רק מקורות אמינים, בלי פוליטיקה ובלי מלחמה, בלי להעתיק טקסט או תמונות מהכתבה, בלי כפילויות.
"""
import datetime, json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import post

ROOT = Path(__file__).parent
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
TRUSTED = ("ynet.co.il", "mako.co.il", "haaretz.co.il", "maariv.co.il", "israelhayom.co.il", "walla.co.il", "kan.org.il",
           "n12.co.il", "calcalist.co.il", "globes.co.il", "themarker.com", "timesofisrael.com", "jpost.com", "i24news.tv",
           "gov.il", "ac.il", "technion.ac.il", "weizmann.ac.il", "huji.ac.il", "tau.ac.il", "bgu.ac.il", "biu.ac.il",
           "haifa.ac.il", "sheba.co.il", "hadassah.org.il", "clalit.co.il", "maccabi4u.co.il", "ice.co.il", "geektime.co.il",
           "nocamels.com", "israel21c.org", "davar1.co.il", "kikar.co.il", "srugim.co.il", "news1.co.il", "bhol.co.il")


def gemini(prompt):
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}],
                       "generationConfig": {"temperature": 0.5}}).encode()
    for model in ("gemini-flash-latest", "gemini-flash-lite-latest"):
        for attempt in range(2):
            try:
                req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                             data=body, headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
                with urllib.request.urlopen(req, timeout=120) as r:
                    j = json.loads(r.read())
                c = j["candidates"][0]
                txt = "".join(p.get("text", "") for p in c["content"]["parts"])
                links = [g["web"]["uri"] for g in c.get("groundingMetadata", {}).get("groundingChunks", []) if "web" in g]
                return txt, links
            except Exception as e:
                print(f"Gemini ({model}) נכשל:", str(e)[:200], flush=True)
                time.sleep(15)
    return None, []


def resolve(url):
    """קישורי הגראונדינג של גוגל מפנים דרך כתובת ביניים - מגיעים לכתובת האמיתית."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}, method="HEAD")
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.geturl()
    except Exception:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
                return r.geturl()
        except Exception:
            return url


def trusted(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    return any(host == d or host.endswith("." + d) for d in TRUSTED)


def card(title, out):
    from bidi.algorithm import get_display
    W, H = 1080, 1080
    im = Image.new("RGB", (W, H), (255, 214, 120))
    top = Image.new("RGB", (W, H), (255, 160, 90))
    im = Image.composite(top, im, Image.linear_gradient("L").resize((W, H)))
    d = ImageDraw.Draw(im)
    f1 = ImageFont.truetype(str(post.FONT), 64, layout_engine=ImageFont.Layout.BASIC)
    f2 = ImageFont.truetype(str(post.FONT), 70, layout_engine=ImageFont.Layout.BASIC)
    f3 = ImageFont.truetype(str(post.FONT), 36, layout_engine=ImageFont.Layout.BASIC)
    def center(t, f, y, fill):
        t = get_display(t); w = d.textlength(t, font=f); d.text(((W - w) / 2, y), t, font=f, fill=fill)
    center("החדשה הטובה של היום", f1, 150, (90, 40, 10))
    lines = post.wrap_rtl(d, title, f2, W - 160)[:5]
    y = 420 - len(lines) * 45
    for l in lines:
        l = get_display(l); w = d.textlength(l, font=f2); d.text(((W - w) / 2, y), l, font=f2, fill=(40, 20, 5)); y += 100
    center("רם מנשה – ספרים, הרצאות ומוצרי אלוורה", f3, 960, (90, 40, 10))
    im.save(out, quality=90)


def post_photo(img, caption):
    data = img.read_bytes()
    b = "----gn" + str(int(time.time()))
    parts = [f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
             for k, v in {"caption": caption, "access_token": post.FB_TOKEN}.items()]
    parts.append(f"--{b}\r\nContent-Disposition: form-data; name=\"source\"; filename=\"goodnews.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n".encode() + data + b"\r\n")
    parts.append(f"--{b}--\r\n".encode())
    try:
        r = post.http(f"{post.GRAPH}/{post.FB_PAGE_ID}/photos", data=b"".join(parts),
                      headers={"Content-Type": f"multipart/form-data; boundary={b}"}, timeout=180)
    except urllib.error.HTTPError as e:
        sys.exit(f"Facebook: {e.code} {e.read().decode()[:400]}")
    return json.loads(r).get("post_id") or json.loads(r).get("id")


def main():
    if not (KEY and post.FB_PAGE_ID and post.FB_TOKEN):
        sys.exit("חסר מפתח Gemini או פייסבוק")
    state = post.load_state()
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=2)).date().isoformat()
    if state.get("goodnews_last") == today:
        print("כבר פורסמה חדשה טובה היום"); return
    used = state.get("goodnews", [])[-200:]
    prompt = ("חפש בגוגל חדשות מישראל מ-48 השעות האחרונות ובחר ידיעה חיובית ומחממת לב אחת: הישג רפואי או מדעי, המצאה, "
              "התנדבות ועזרה לזולת, הצלחה של אדם פרטי, קהילה, טבע, חקלאות, ספורט (ניצחון אישי) או תרבות.\n"
              "אסור: פוליטיקה, בחירות, ממשלה, מלחמה, צבא, ביטחון, פיגועים, תאונות, מחלות קשות, פשע, מחלוקות דתיות.\n"
              "רק ממקור חדשות ישראלי מוכר או אתר רשמי (אוניברסיטה, בית חולים, gov.il). אל תמציא שום פרט.\n"
              f"אל תבחר ידיעה שכבר פורסמה (כתובות שכבר פורסמו): {', '.join(used[-30:]) or 'אין'}.\n"
              "החזר רק JSON במבנה: {\"title\": \"כותרת קצרה ומעוררת חיוך בעברית, עד 9 מילים\", "
              "\"summary\": \"3-4 משפטים בעברית פשוטה, במילים שלך (לא העתקה מהכתבה), מה קרה ולמה זה משמח\", "
              "\"source_name\": \"שם האתר\", \"source_url\": \"כתובת הכתבה\"}")
    txt, links = gemini(prompt)
    if not txt:
        sys.exit("Gemini לא החזיר תשובה")
    m = re.search(r"\{.*\}", txt, re.S)
    try:
        item = json.loads(m.group(0))
    except Exception:
        sys.exit("תשובה לא תקינה: " + txt[:200])
    url = item.get("source_url", "")
    cands = [url] + links
    real = next((u for u in (resolve(c) for c in cands if c) if trusted(u)), None)
    if not real:
        sys.exit(f"אין מקור אמין - לא מפרסם היום ({url})")
    if real in used:
        sys.exit("הידיעה כבר פורסמה - לא מפרסם היום")
    title, summary = item["title"].strip(), item["summary"].strip()
    caption = (f"☀️ החדשה הטובה של היום\n\n{title}\n\n{summary}\n\n"
               f"📰 המקור: {item.get('source_name', '').strip()} – {real}\n\n#חדשות_טובות #ישראל #אופטימיות")
    img = ROOT / "goodnews.jpg"
    card(title, img)
    pid = post_photo(img, caption)
    print("פורסם:", title, "|", real, "|", pid)
    state.setdefault("goodnews", []).append(real)
    state["goodnews_last"] = today
    post.save_state(state)


if __name__ == "__main__":
    main()
