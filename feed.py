#!/usr/bin/env python3
"""
פיד ה-RSS של "עומדים על הרגליים", שמתארח ב-GitHub (במקום Spotify for Creators).

  python feed.py import   - ייבוא חד-פעמי: מעתיק את כל הפרקים מהפיד הישן (anchor.fm) עם אותם GUID,
                            כולל קבצי השמע והתמונות (לשחרור "audio" ב-GitHub), ובונה docs/feed.xml
  python feed.py add      - מוסיף פרקים חדשים מתיקיית incoming/ (NN.mp3 + NN.json), ובונה מחדש את הפיד
  python feed.py build    - רק בונה מחדש את docs/feed.xml מתוך episodes.json

episodes.json הוא מקור האמת. הפיד נבנה ממנו בכל פעם.
העלאת קבצים לשחרור נעשית עם gh (ב-GitHub Actions יש GH_TOKEN).
"""
import polite  # פניות מנומסות – ראו polite.py
import email.utils
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "episodes.json"
FEED = ROOT / "docs" / "feed.xml"
INCOMING = ROOT / "incoming"
WORK = ROOT / "work"

REPO = os.environ.get("GITHUB_REPOSITORY", "r0542829332-code/omdim-social")
OWNER, NAME = REPO.split("/")
RELEASE = "audio"
MEDIA_BASE = f"https://github.com/{REPO}/releases/download/{RELEASE}"
FEED_URL = os.environ.get("NEW_FEED_URL", f"https://{OWNER}.github.io/{NAME}/feed.xml")
OLD_FEED = os.environ.get("OLD_FEED_URL", "https://anchor.fm/s/f5558ea8/podcast/rss")
SHOW_URL = "https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob"
BOOK_URL = ("https://bookpod.co.il/book/%D7%A2%D7%95%D7%9E%D7%93%D7%99%D7%9D-"
            "%D7%A2%D7%9C-%D7%94%D7%A8%D7%92%D7%9C%D7%99%D7%9D-34836")
HOME_URL = f"https://{OWNER}.github.io/{NAME}/"
STORE_URL = "https://bookpod.co.il/author/%D7%A8%D7%9D-%D7%A9%D7%9E%D7%A8%D7%99%D7%94%D7%95-%D7%9E%D7%A0%D7%A9%D7%94"


def _book_links():
    """שם ספר → הקישור שלו בבוקפוד, מתוך books.json (הארוכים קודם, כדי ש"מילה שבונה" לא ייתפס כשם קצר יותר)."""
    try:
        books = json.loads((ROOT / "books.json").read_text(encoding="utf-8"))
    except Exception:
        books = []
    links = {b["t"]: "https://bookpod.co.il/book/" + urllib.parse.quote(b["u"]) for b in books if b.get("t") and b.get("u")}
    links["מילה שבונה"] = "https://bookpod.co.il/book/33898"  # רם ביקש תמיד את הקישור הזה (9.12.2026)
    return sorted(links.items(), key=lambda kv: -len(kv[0]))


BOOK_LINKS = _book_links()


def with_store(desc):
    """ביקש רם 8.12.2026: בכל פרק של ספר יופיע קישור לחנות הספרים שלו בבוקפוד.
    ביקש רם 20.12.2026: הקישור לספר עצמו יופיע כבר בשורה הראשונה של התיאור, כי רוב המאזינים לא גוללים עד הסוף."""
    desc = desc or ""
    if desc.startswith('<p>📖 '):
        return desc
    head = desc[:600]
    # 26.12.2026: רק שם ספר במירכאות. בלי זה "מדריך פשוט, צעד אחר צעד" בתיאור של "זכות, לא בושה"
    # קיבל בטעות את הקישור לספר "צעד אחר צעד". אם כמה ספרים מופיעים - הראשון בתיאור.
    found = [(m.start(), t, u) for t, u in BOOK_LINKS for m in [re.search('["“״]' + re.escape(t), head)] if m]
    book = min(found)[1:] if found else None
    # רווח ושורה חדשה אחרי הקישור: בספוטיפיי הקישור נדבק למילה הראשונה של הפסקה הבאה ("bookpod.co.ilפרק 18")
    if book:
        top = f'<p>📖 הספר "{html.escape(book[0])}" בבוקפוד: <a href="{html.escape(book[1])}">bookpod.co.il</a> </p>\n'
    else:
        top = f'<p>📖 כל הספרים של רם שמריהו מנשה: <a href="{html.escape(STORE_URL)}">bookpod.co.il</a> </p>\n'
    if STORE_URL not in desc:
        desc += (f'<p>📚 כל הספרים של רם שמריהו מנשה בחנות: '
                 f'<a href="{html.escape(STORE_URL)}">bookpod.co.il</a></p>')
    return top + desc


TRANSCRIPTS = ROOT / "docs" / "transcripts"
BOOK_PREFIX = "עומדים על הרגליים – "
SESSIONS_TOTAL = 48
# מילות מפתח לערוץ (תגית itunes:keywords). רשימה קצרה ועניינית, בלי דחיסה.
KEYWORDS = "שיווי משקל,מניעת נפילות,צ'יקונג,טאי צ'י,גיל הזהב,תרגול עדין,הליכה בטוחה,ספר שמע"
NS = {"itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd"}
UA = {"User-Agent": "Mozilla/5.0 (omdim-feed)"}



OP3 = "https://op3.dev/e/"


def op3(url):
    """מונה הורדות חינמי ופתוח (OP3, ביקש רם 6.12.2026): הקישור עובר דרך op3.dev, נספר ומופנה לקובץ המקורי."""
    url = url.replace(OP3, "")
    return OP3 + (url.split("://", 1)[1] if "://" in url else url)

def log(*a):
    print(*a, flush=True)


def fetch(url, timeout=300):
    req = urllib.request.Request(url, headers=UA)
    with polite.urlopen(req, timeout=timeout) as r:
        return r.read()


def load():
    return json.loads(DB.read_text(encoding="utf-8"))


def save(db):
    DB.write_text(json.dumps(db, ensure_ascii=False, indent=1), encoding="utf-8")


def gh(*args):
    subprocess.run(["gh", *args], check=True)


def ensure_release():
    r = subprocess.run(["gh", "release", "view", RELEASE], capture_output=True)
    if r.returncode != 0:
        gh("release", "create", RELEASE, "--title", "audio", "--notes", "קבצי השמע של הפודקאסט")


def upload(paths):
    if paths:
        ensure_release()
        gh("release", "upload", RELEASE, *map(str, paths), "--clobber")


def duration_of(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True).stdout
    s = int(float(out.strip() or 0))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


# ---------- ייבוא חד-פעמי ----------
def cmd_import():
    if DB.exists() and load().get("items"):
        sys.exit("episodes.json כבר קיים - הייבוא כבר בוצע. (כדי לייבא מחדש, מחקו אותו קודם)")
    root = ET.fromstring(fetch(OLD_FEED))
    ch = root.find("channel")
    img = ch.find("itunes:image", NS)
    cat = ch.find("itunes:category", NS)
    WORK.mkdir(exist_ok=True)
    show_img = ""
    if img is not None and img.get("href"):
        p = WORK / "show.jpg"
        p.write_bytes(fetch(img.get("href")))
        show_img = p
    db = {"channel": {
        "title": ch.findtext("title") or "",
        "description": ch.findtext("description") or "",
        "author": ch.findtext("itunes:author", namespaces=NS) or ch.findtext("author") or "",
        "language": ch.findtext("language") or "he",
        "category": cat.get("text") if cat is not None else "Health & Fitness",
        "explicit": "false",
        "image": f"{MEDIA_BASE}/show.jpg" if show_img else "",
    }, "items": []}
    files = [show_img] if show_img else []
    cover = ROOT / "cover.jpg"   # תמונת הכריכה לפרקים החדשים
    if cover.exists():
        files.append(cover)
        db["channel"]["episode_image"] = f"{MEDIA_BASE}/cover.jpg"
    items = ch.findall("item")
    for n, it in enumerate(items, 1):
        guid = (it.findtext("guid") or "").strip()
        enc = it.find("enclosure")
        h = hashlib.sha1(guid.encode()).hexdigest()[:12]
        mp3 = WORK / f"old_{h}.mp3"
        log(f"[{n}/{len(items)}] {it.findtext('title')}")
        if not mp3.exists():
            mp3.write_bytes(fetch(enc.get("url"), timeout=900))
        files.append(mp3)
        eimg = it.find("itunes:image", NS)
        image = ""
        if eimg is not None and eimg.get("href"):
            jp = WORK / f"old_{h}.jpg"
            try:
                jp.write_bytes(fetch(eimg.get("href")))
                files.append(jp)
                image = f"{MEDIA_BASE}/{jp.name}"
            except Exception as e:
                log("  תמונה לא ירדה:", e)
        db["items"].append({
            "guid": guid,  # חובה: אותו GUID כמו בפיד הישן, כדי שלא ייווצרו כפילויות אצל המאזינים
            "title": it.findtext("title") or "",
            "description": it.findtext("description") or "",
            "pubDate": it.findtext("pubDate") or "",
            "audio": f"{MEDIA_BASE}/{mp3.name}",
            "length": mp3.stat().st_size,
            "duration": it.findtext("itunes:duration", namespaces=NS) or duration_of(mp3),
            "image": image,
            "episodeType": it.findtext("itunes:episodeType", namespaces=NS) or "full",
        })
    db["items"].reverse()  # מהישן לחדש
    upload(files)
    save(db)
    build()
    log(f"יובאו {len(db['items'])} פרקים")


# ---------- פרק חדש ----------
def default_description(title, it=None):
    """תיאור טבעי לפרק בספר "עומדים על הרגליים". בלי הבטחות רפואיות, עם ההבהרה הקבועה."""
    it = it or {}
    e = html.escape
    t = title.replace(BOOK_PREFIX, "")
    blurb = it.get("blurb") or f"{t}."
    if it.get("season") == 2 and it.get("episode", 0) > SESSIONS_TOTAL:
        where = f"פרק הסיום, אחרי {SESSIONS_TOTAL} המפגשים, בספר השמע"
    elif it.get("season") == 2:
        where = f"מפגש {it['episode']} מתוך {SESSIONS_TOTAL} בספר השמע"
    else:
        where = "פרק מבוא מתוך ספר השמע"
    return (f"<p>{e(blurb)}</p>"
            f"<p>{where} \"עומדים על הרגליים\" מאת רם שמריהו מנשה: תרגול עדין לשיפור שיווי המשקל "
            "ולמניעת נפילות, בהשראת צ'יקונג וטאי צ'י. מתאים לתרגול בגיל הזהב, בבית, ליד כיסא יציב "
            "ובקצב שלכם.</p>"
            f"<p>כל המפגשים לפי הסדר, ותמלולים: <a href=\"{e(HOME_URL)}\">{e(HOME_URL)}</a><br>"
            f"הספר המודפס: <a href=\"{e(BOOK_URL)}\">bookpod.co.il</a></p>"
            "<p>התרגול אינו מחליף ייעוץ רפואי. אם יש לכם בעיה רפואית, התייעצו עם הרופא לפני שמתחילים.</p>")


def transcript_links(it):
    """קישורי תמלול לפרק, אם התמלול כבר נוצר ב-docs/transcripts/."""
    out = []
    for ext, typ in (("vtt", "text/vtt"), ("txt", "text/plain")):
        if (TRANSCRIPTS / f"{it['guid']}.{ext}").exists():
            out.append((f"{HOME_URL}transcripts/{it['guid']}.{ext}", typ))
    return out


def cmd_add():
    db = load()
    have = {i["guid"] for i in db["items"]}
    files, added = [], []
    for meta in sorted(INCOMING.glob("*.json")):
        m = json.loads(meta.read_text(encoding="utf-8"))
        mp3 = meta.with_suffix(".mp3")
        if not mp3.exists():
            log("חסר קובץ שמע עבור", meta.name)
            continue
        # GUID קבוע לפי מספר המפגש: גם אם אותו מפגש נשלח פעמיים, הוא לא ייכנס פעמיים
        if m.get("replace") and m.get("guid") in have:
            # החלפת שמע (ותיאור, אם נשלח) של פרק קיים לפי GUID, גם בפרקים הישנים של "עומדים על הרגליים"
            # (ביקש רם 23.12.2026: לחתוך הוראות הקראה באנגלית בלי להקליט מחדש). שם קובץ חדש כדי שהאפליקציות יורידו מחדש.
            it = next(i for i in db["items"] if i["guid"] == m["guid"])
            stem = it["audio"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
            name = f"{stem}_{m['replace']}.mp3"
            dst = WORK / name
            WORK.mkdir(exist_ok=True)
            dst.write_bytes(mp3.read_bytes())
            files.append(dst)
            it.update({"audio": f"{MEDIA_BASE}/{name}", "length": dst.stat().st_size, "duration": duration_of(dst)})
            for k in ("title", "description"):
                if m.get(k):
                    it[k] = m[k]
            for ext in ("vtt", "txt", "html", "summary.json"):  # תמלול חדש ייווצר אוטומטית
                (TRANSCRIPTS / f"{it['guid']}.{ext}").unlink(missing_ok=True)
            added.append(it["title"] + " (הוחלף)")
            continue
        if m.get("book") in ("zchut", "refua") or (ROOT / "books" / str(m.get("book")) / "book.json").exists():  # כל ספרי השמע באותו ערוץ (4.12, 8.12, 9.12.2026)
            bk = m["book"]
            guid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{bk}/{m['n']}"))
            if guid in have and m.get("replace"):
                # החלפת השמע של פרק קיים באותו GUID (ביקש רם 20.12.2026: גרסה מתוקנת של "החותם האנושי").
                # המאזינים לא מקבלים פרק כפול; שם קובץ חדש כדי שספוטיפיי ואפל יורידו את השמע מחדש.
                name = f"{bk}_{int(m['n']):02d}_{m['replace']}.mp3"
                dst = WORK / name
                WORK.mkdir(exist_ok=True)
                dst.write_bytes(mp3.read_bytes())
                files.append(dst)
                it = next(i for i in db["items"] if i["guid"] == guid)
                it.update({"audio": f"{MEDIA_BASE}/{name}", "length": dst.stat().st_size, "duration": duration_of(dst)})
                for k in ("title", "description"):
                    if m.get(k):
                        it[k] = m[k]
                added.append(m["title"] + " (הוחלף)")
                continue
            if guid in have:
                log("כבר בפיד:", m["title"]); continue
            name = f"{bk}_{int(m['n']):02d}.mp3"
            image = db["channel"].get("episode_image", "")
            cov = ROOT / "refua" / "cover.jpg" if bk == "refua" else ROOT / "books" / bk / "cover.jpg"
            if bk != "zchut" and cov.exists():  # כריכה מרובעת של הספר
                WORK.mkdir(exist_ok=True)
                (WORK / f"{bk}_cover.jpg").write_bytes(cov.read_bytes())
                if WORK / f"{bk}_cover.jpg" not in files:
                    files.append(WORK / f"{bk}_cover.jpg")
                image = f"{MEDIA_BASE}/{bk}_cover.jpg"
            dst = WORK / name
            WORK.mkdir(exist_ok=True)
            dst.write_bytes(mp3.read_bytes())
            files.append(dst)
            db["items"].append({
                "guid": guid, "title": m["title"], "description": m["description"],
                "season": 3 if bk == "zchut" else 4 if bk == "refua" else json.loads((ROOT / "books" / bk / "book.json").read_text(encoding="utf-8"))["season"], "episode": int(m["n"]), "book": bk,
                "pubDate": email.utils.formatdate(time.time() + len(added), usegmt=True),
                "audio": f"{MEDIA_BASE}/{name}", "length": dst.stat().st_size,
                "duration": duration_of(dst), "image": image,
                "episodeType": m.get("episodeType", "full")})
            have.add(guid); added.append(m["title"])
            continue
        guid = m.get("guid") or str(uuid.uuid5(uuid.NAMESPACE_URL, f"omdim/{m['section']}/{m.get('part', 0)}"))
        if guid in have:
            log("כבר בפיד:", m["title"])
            continue
        name = f"omdim_{m['section']}{'_' + str(m['part']) if m.get('part') else ''}.mp3"
        dst = WORK / name
        WORK.mkdir(exist_ok=True)
        dst.write_bytes(mp3.read_bytes())
        files.append(dst)
        title = m["title"].replace(BOOK_PREFIX, "")  # בלי שם הספר בכל כותרת (כללי Apple)
        item = {"season": 2, "episode": int(m["section"]), "book": "omdim"}
        db["items"].append({
            "guid": guid, "title": title,
            "description": m.get("description") or default_description(title, item), **item,
            "pubDate": email.utils.formatdate(time.time() + len(added), usegmt=True),
            "audio": f"{MEDIA_BASE}/{name}", "length": dst.stat().st_size,
            "duration": duration_of(dst), "image": db["channel"].get("episode_image", ""),
            "episodeType": "full", "section": m["section"],
        })
        have.add(guid)
        added.append(title)
    upload(files)
    save(db)
    build()
    for p in INCOMING.glob("*"):
        if p.name != ".gitkeep":
            p.unlink()
    print("נוספו:\n  " + "\n  ".join(added) if added else "לא נוספו פרקים חדשים", flush=True)


# ---------- בניית הפיד ----------
def cdata(s):
    return "<![CDATA[" + (s or "").replace("]]>", "]]]]><![CDATA[>") + "]]>"


def build():
    db = load()
    c = db["channel"]
    e = html.escape
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" '
           'xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/" '
           'xmlns:podcast="https://podcastindex.org/namespace/1.0">',
           "<channel>",
           f"<title>{cdata(c['title'])}</title>",
           f"<description>{cdata(c['description'])}</description>",
           f"<link>{e(HOME_URL)}</link>",
           f'<atom:link href="{e(FEED_URL)}" rel="self" type="application/rss+xml"/>',
           f"<language>{e(c['language'])}</language>",
           f"<copyright>{cdata(c['author'])}</copyright>",
           f"<lastBuildDate>{email.utils.formatdate(usegmt=True)}</lastBuildDate>",
           f"<itunes:author>{cdata(c['author'])}</itunes:author>",
           f"<itunes:summary>{cdata(c['description'])}</itunes:summary>",
           "<itunes:type>episodic</itunes:type>",
           f"<itunes:keywords>{e(KEYWORDS)}</itunes:keywords>",
           f"<itunes:explicit>{c.get('explicit', 'false')}</itunes:explicit>",
           f'<itunes:category text="{e(c["category"])}"/>']
    if c.get("email"):
        out.append(f"<itunes:owner><itunes:name>{cdata(c['author'])}</itunes:name>"
                   f"<itunes:email>{e(c['email'])}</itunes:email></itunes:owner>")
    if c.get("image"):
        out.append(f'<itunes:image href="{e(c["image"])}"/>')
        out.append(f"<image><url>{e(c['image'])}</url><title>{cdata(c['title'])}</title>"
                   f"<link>{e(HOME_URL)}</link></image>")
    for it in reversed(db["items"]):  # החדש ראשון
        out += ["<item>",
                f"<title>{cdata(it['title'])}</title>",
                f"<description>{cdata(with_store(it['description']))}</description>",
                f"<itunes:summary>{cdata(with_store(it['description']))}</itunes:summary>",
                f'<guid isPermaLink="false">{e(it["guid"])}</guid>',
                f"<pubDate>{e(it['pubDate'])}</pubDate>",
                f'<enclosure url="{e(op3(it["audio"]))}" length="{it["length"]}" type="audio/mpeg"/>',
                f"<itunes:duration>{e(it['duration'])}</itunes:duration>",
                "<itunes:explicit>false</itunes:explicit>",
                f"<itunes:episodeType>{e(it.get('episodeType', 'full'))}</itunes:episodeType>"]
        if it.get("season"):
            out.append(f"<itunes:season>{int(it['season'])}</itunes:season>")
        if it.get("episode"):
            out.append(f"<itunes:episode>{int(it['episode'])}</itunes:episode>")
        for url, typ in transcript_links(it):
            out.append(f'<podcast:transcript url="{e(url)}" type="{typ}" language="he"/>')
        if it.get("image"):
            out.append(f'<itunes:image href="{e(it["image"])}"/>')
        out.append("</item>")
    out += ["</channel>", "</rss>", ""]
    FEED.parent.mkdir(exist_ok=True)
    FEED.write_text("\n".join(out), encoding="utf-8")
    (FEED.parent / ".nojekyll").write_text("")
    ET.fromstring(FEED.read_bytes())  # בדיקה שה-XML תקין
    log(f"נבנה {FEED} עם {len(db['items'])} פרקים")
    build_sub(db)


SUB_FEEDS = {  # פודקאסט נפרד לרומן (16.12.2026): קהל של ספרות ומדע בדיוני, לא של בריאות
    "chotam": {"title": "החותם האנושי – רומן בעברית | ספר שמע מאת רם שמריהו מנשה",
               "description": "רומן שמתרחש בין 2032 ל-2038: מבקר בטיחות ישראלי, מודל בינה מלאכותית שיצא משליטה, והמאבק לשמור על מה שהופך אותנו לבני אדם. "
                              "פרק חדש בכל יום, בהקראה בכמה קולות. כל הדמויות והאירועים בדויים; הקריינות נוצרה בקולות סינתטיים.",
               "category": "Fiction", "sub": "Science Fiction", "keywords": "החותם האנושי,רומן,מדע בדיוני,בינה מלאכותית,ספר שמע,ספרות עברית",
               "cover": "books/chotam/cover.jpg"},
}


def build_sub(db):
    import shutil
    e = html.escape
    c = db["channel"]
    for slug, m in SUB_FEEDS.items():
        items = [it for it in db["items"] if it.get("book") == slug]
        if not items:
            continue
        d = FEED.parent / slug
        d.mkdir(exist_ok=True)
        if (ROOT / m["cover"]).exists():
            shutil.copy(ROOT / m["cover"], d / "cover.jpg")
        img = f"https://{OWNER}.github.io/{NAME}/{slug}/cover.jpg"
        url = f"https://{OWNER}.github.io/{NAME}/{slug}.xml"
        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" '
               'xmlns:atom="http://www.w3.org/2005/Atom" xmlns:podcast="https://podcastindex.org/namespace/1.0">', "<channel>",
               f"<title>{cdata(m['title'])}</title>", f"<description>{cdata(m['description'])}</description>",
               f"<link>{e(HOME_URL)}</link>", f'<atom:link href="{e(url)}" rel="self" type="application/rss+xml"/>',
               f"<language>he</language>", f"<copyright>{cdata(c['author'])}</copyright>",
               f"<lastBuildDate>{email.utils.formatdate(usegmt=True)}</lastBuildDate>",
               f"<itunes:author>{cdata(c['author'])}</itunes:author>", f"<itunes:summary>{cdata(m['description'])}</itunes:summary>",
               "<itunes:type>serial</itunes:type>", f"<itunes:keywords>{e(m['keywords'])}</itunes:keywords>",
               "<itunes:explicit>false</itunes:explicit>",
               f'<itunes:category text="{e(m["category"])}"><itunes:category text="{e(m["sub"])}"/></itunes:category>',
               f"<itunes:owner><itunes:name>{cdata(c['author'])}</itunes:name><itunes:email>{e(c.get('email', ''))}</itunes:email></itunes:owner>",
               f'<itunes:image href="{e(img)}"/>', f"<image><url>{e(img)}</url><title>{cdata(m['title'])}</title><link>{e(HOME_URL)}</link></image>"]
        for it in sorted(items, key=lambda x: int(x.get("episode") or 0)):
            out += ["<item>", f"<title>{cdata(it['title'])}</title>",
                    f"<description>{cdata(with_store(it['description']))}</description>",
                    f'<guid isPermaLink="false">{e(it["guid"])}-{slug}</guid>', f"<pubDate>{e(it['pubDate'])}</pubDate>",
                    f'<enclosure url="{e(op3(it["audio"]))}" length="{it["length"]}" type="audio/mpeg"/>',
                    f"<itunes:duration>{e(it['duration'])}</itunes:duration>", "<itunes:explicit>false</itunes:explicit>",
                    f"<itunes:episodeType>{e(it.get('episodeType', 'full'))}</itunes:episodeType>",
                    f"<itunes:episode>{int(it.get('episode') or 0)}</itunes:episode>", f'<itunes:image href="{e(img)}"/>', "</item>"]
        out += ["</channel>", "</rss>", ""]
        f = FEED.parent / f"{slug}.xml"
        f.write_text("\n".join(out), encoding="utf-8")
        ET.fromstring(f.read_bytes())
        log(f"נבנה {f} עם {len(items)} פרקים")


if __name__ == "__main__":
    {"import": cmd_import, "add": cmd_add, "build": build}[sys.argv[1] if len(sys.argv) > 1 else "build"]()
