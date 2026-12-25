"""בדיקת קישורים שבועית (ביקש רם 25.12.2026): כל הקישורים באתר ובתיאורי הפרקים בפיד עדיין עובדים?
הדוח נשלח לרם בטלגרם, לאותו צ'אט של דוח הבוקר.

- קישורים לאתר עצמו (r0542829332-code.github.io/omdim-social) נבדקים מול הקבצים במאגר, בלי פנייה לרשת.
- קובצי השמע של הפרקים (github.com/.../releases/download) נבדקים דרך ה-API של GitHub, בכמה פניות בלבד.
- קישורים חיצוניים: פנייה קלה (HEAD) לכל קישור, דרך polite (מרווח בין פניות לאותו שרת), ורק אם robots.txt של
  האתר מתיר. רשתות חברתיות וחנויות שאוסרות בדיקה אוטומטית בתנאי השימוש שלהן – לא נבדקות בכלל.
"""
import polite  # פניות מנומסות – ראו polite.py
import glob, json, os, re, socket, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from html import escape, unescape
from pathlib import Path

ROOT = Path(__file__).parent
DOCS = ROOT / "docs"
SITE = "r0542829332-code.github.io"
BASE = "/omdim-social/"
REPO = "r0542829332-code/omdim-social"
UA = "omdim-social-linkcheck/1.0 (+https://r0542829332-code.github.io/omdim-social/)"
TG = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
GH = os.environ.get("GITHUB_TOKEN", "").strip()

# לא נבדקים אוטומטית: רשתות חברתיות וחנויות שתנאי השימוש שלהן אוסרים גישה אוטומטית,
# קישורי שיתוף (פותחים חלון שיתוף, לא דף), ושירותים טכניים שאינם דף.
SKIP = ("facebook.com", "fb.me", "instagram.com", "threads.com", "threads.net", "twitter.com", "x.com", "tiktok.com",
        "linkedin.com", "wa.me", "whatsapp.com", "spotify.com", "amazon.", "youtube.com", "youtu.be", "pinterest.",
        "bsky.app", "schema.org", "googleapis.com", "gstatic.com", "googletagmanager.com", "google-analytics.com",
        "w3.org", "apple.com", "op3.dev", "purl.org", "search.yahoo.com", "itunes.com", "sitemaps.org",
        "podcastindex.org/namespace", "t.me/share", "/formResponse")


def where(f):
    """שם קריא למקום שבו נמצא הקישור."""
    rel = Path(f).relative_to(DOCS).as_posix()
    if rel.endswith(".xml"):
        return f"תיאורי הפרקים ({rel})"
    return "https://" + SITE + BASE + re.sub(r"index\.html$", "", rel)


def collect():
    urls = {}
    for f in sorted(glob.glob(str(DOCS / "**" / "*.html"), recursive=True) + glob.glob(str(DOCS / "*.xml"))):
        t = Path(f).read_text(encoding="utf-8", errors="ignore")
        page = where(f)
        found = re.findall(r'(?:href|src)=["\']([^"\'#\s]+)', t) + re.findall(r'https?://[^\s"\'<>)\]]+', unescape(t))
        for u in found:
            u = unescape(u).strip().rstrip(".,;")
            if "'+" in u or "${" in u or "{{" in u:  # קישור שנבנה בקוד, לא כתובת אמיתית
                continue
            if not u.startswith("http"):
                if f.endswith(".xml") or u.startswith(("mailto:", "tel:", "javascript:", "data:", "sms:")):
                    continue
                u = urllib.parse.urljoin(page if page.startswith("http") else "https://" + SITE + BASE, u)
            if "op3.dev/e/" in u:  # מונה ההאזנות של הפודקאסט עוטף את כתובת הקובץ – בודקים את הקובץ עצמו
                u = "https://" + u.split("op3.dev/e/", 1)[1].removeprefix("https://")
            u = u.split("#")[0]
            s = urllib.parse.urlsplit(u)
            if not s.netloc:
                continue
            # אותה כתובת בכתב רגיל ובקידוד אחוזים נספרת פעם אחת
            u = urllib.parse.urlunsplit((s.scheme, s.netloc, urllib.parse.quote(urllib.parse.unquote(s.path), safe="/%:@!$&'()*+,;=-._~"),
                                         s.query, ""))
            urls.setdefault(u, set()).add(page)
    return urls


def local_ok(u):
    path = urllib.parse.unquote(urllib.parse.urlsplit(u).path)
    if not path.startswith(BASE):
        return None  # אתר אחר באותו דומיין – נבדק כמו קישור חיצוני
    p = DOCS / path[len(BASE):]
    return p.is_file() or (p / "index.html").is_file() or Path(str(p) + ".html").is_file()


def release_assets():
    """שמות כל הקבצים שהועלו ל-Releases של המאגר (לפי תגית)."""
    have, page = set(), 1
    while GH and page <= 20:
        rq = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases?per_page=100&page={page}",
                                    headers={"Authorization": f"Bearer {GH}", "User-Agent": UA})
        with polite.urlopen(rq, timeout=60) as r:
            rel = json.loads(r.read())
        for x in rel:
            for a in x.get("assets", []):
                have.add(f"{x['tag_name']}/{a['name']}")
        if len(rel) < 100:
            break
        page += 1
    return have


_robots = {}


def allowed(u):
    s = urllib.parse.urlsplit(u)
    key = f"{s.scheme}://{s.netloc}"
    if key not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rq = urllib.request.Request(key + "/robots.txt", headers={"User-Agent": UA})
            with polite.urlopen(rq, timeout=20) as r:
                rp.parse(r.read().decode("utf-8", "ignore").splitlines())
        except urllib.error.HTTPError as e:
            rp.parse([] if e.code >= 400 else ["User-agent: *", "Disallow: /"])
        except Exception:
            rp.parse([])
        _robots[key] = rp
    return _robots[key].can_fetch(UA, u)


def check(u):
    """מחזיר (תקין?, הסבר). קישור שהשרת חוסם לבדיקה אוטומטית לא נחשב שבור."""
    for method in ("HEAD", "GET"):
        rq = urllib.request.Request(u, method=method, headers={"User-Agent": UA, "Range": "bytes=0-0"} if method == "GET"
                                    else {"User-Agent": UA})
        try:
            with polite.urlopen(rq, timeout=30, idempotent=True) as r:
                return True, str(r.status)
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return False, f"הדף לא קיים ({e.code})"
            if method == "HEAD" and e.code in (400, 403, 405, 406, 501):
                continue  # יש שרתים שלא עונים ל-HEAD – מנסים פעם אחת בקריאה רגילה
            if e.code in (401, 403, 429):
                return True, f"השרת לא מאפשר בדיקה אוטומטית ({e.code})"
            if e.code >= 500:
                return None, f"תקלה בשרת ({e.code}), אולי זמנית"
            return True, str(e.code)
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
            reason = getattr(e, "reason", e)
            if isinstance(reason, socket.gaierror):
                return False, "האתר לא קיים יותר (שם הדומיין לא נמצא)"
            return None, "לא ענה, אולי זמנית"
    return True, "?"


def report_chat():
    try:
        chat = json.loads((ROOT / "state.json").read_text(encoding="utf-8")).get("report_chat")
    except Exception:
        chat = None
    if not chat:
        try:
            import challenge
            chat = challenge.load().get("report_chat")
        except Exception as e:
            print("קריאת מזהה הצ'אט נכשלה:", e)
    return chat


def send(text):
    chat = report_chat()
    if not TG or not chat:
        print("אין טוקן טלגרם או צ'אט לדוח – הדוח מודפס בלבד")
        return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[:4000], "parse_mode": "HTML",
                                   "disable_web_page_preview": "true"}).encode()
    with polite.urlopen(f"https://api.telegram.org/bot{TG}/sendMessage", data=data, timeout=60) as r:
        print("נשלח בטלגרם" if json.loads(r.read()).get("ok") else "שליחה נכשלה")


def main():
    urls = collect()
    broken, maybe, skipped, checked = [], [], 0, 0
    assets = None
    for u in sorted(urls):
        host = urllib.parse.urlsplit(u).netloc.lower()
        if host == SITE:
            ok = local_ok(u)
            if ok is not None:
                checked += 1
                if not ok:
                    broken.append((u, "הדף לא קיים באתר", urls[u]))
                continue
        m = re.match(rf"https://github\.com/{REPO}/releases/download/([^/]+/[^/?]+)", u)
        if m:
            if assets is None:
                try:
                    assets = release_assets()
                except Exception as e:
                    print("קריאת Releases נכשלה:", e)
                    assets = set()
            if assets:
                checked += 1
                if urllib.parse.unquote(m.group(1)) not in assets:
                    broken.append((u, "הקובץ לא נמצא (קובץ שמע או תמונה של הפרקים)", urls[u]))
            continue
        if any(s in host or s in u for s in SKIP) or not allowed(u):
            skipped += 1
            continue
        checked += 1
        ok, why = check(u)
        if ok is False:
            broken.append((u, why, urls[u]))
        elif ok is None:
            maybe.append((u, why, urls[u]))

    out = ["<b>🔗 בדיקת קישורים שבועית</b>", f"נבדקו {checked} קישורים באתר ובתיאורי הפרקים."]
    if not broken and not maybe:
        out.append("✅ כל הקישורים עובדים.")
    if broken:
        out.append(f"\n<b>יש לתקן ({len(broken)}):</b>")
        for u, why, pages in broken[:25]:
            out.append(f"• {escape(u)}\n  {why}. נמצא ב: {escape(', '.join(sorted(pages)[:3]))}")
    if maybe:
        out.append(f"\n<b>לא ענו השבוע ({len(maybe)}), נבדוק שוב בשבוע הבא:</b>")
        for u, why, pages in maybe[:10]:
            out.append(f"• {escape(u)} ({why})")
    out.append(f"\n{skipped} קישורים לרשתות חברתיות ולחנויות לא נבדקים אוטומטית, לפי תנאי השימוש שלהן.")
    text = "\n".join(out)
    print(text)
    send(text)


if __name__ == "__main__":
    main()
