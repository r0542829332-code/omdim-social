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
import email.utils
import hashlib
import html
import json
import os
import subprocess
import sys
import time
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
NS = {"itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd"}
UA = {"User-Agent": "Mozilla/5.0 (omdim-feed)"}


def log(*a):
    print(*a, flush=True)


def fetch(url, timeout=300):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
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
def default_description(title):
    t = html.escape(title.replace("עומדים על הרגליים – ", ""))
    link = html.escape(BOOK_URL)
    return (f"<p>{t} – מתוך הספר הקולי \"עומדים על הרגליים\" מאת רם שמריהו מנשה.</p>"
            f"<p>לרכישת הספר: <a href=\"{link}\">{link}</a></p>")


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
        guid = m.get("guid") or str(uuid.uuid5(uuid.NAMESPACE_URL, f"omdim/{m['section']}/{m.get('part', 0)}"))
        if guid in have:
            log("כבר בפיד:", m["title"])
            continue
        name = f"omdim_{m['section']}{'_' + str(m['part']) if m.get('part') else ''}.mp3"
        dst = WORK / name
        WORK.mkdir(exist_ok=True)
        dst.write_bytes(mp3.read_bytes())
        files.append(dst)
        db["items"].append({
            "guid": guid, "title": m["title"],
            "description": m.get("description") or default_description(m["title"]),
            "pubDate": email.utils.formatdate(time.time() + len(added), usegmt=True),
            "audio": f"{MEDIA_BASE}/{name}", "length": dst.stat().st_size,
            "duration": duration_of(dst), "image": db["channel"].get("episode_image", ""),
            "episodeType": "full", "section": m["section"],
        })
        have.add(guid)
        added.append(m["title"])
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
           'xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">',
           "<channel>",
           f"<title>{cdata(c['title'])}</title>",
           f"<description>{cdata(c['description'])}</description>",
           f"<link>{e(SHOW_URL)}</link>",
           f'<atom:link href="{e(FEED_URL)}" rel="self" type="application/rss+xml"/>',
           f"<language>{e(c['language'])}</language>",
           f"<copyright>{cdata(c['author'])}</copyright>",
           f"<lastBuildDate>{email.utils.formatdate(usegmt=True)}</lastBuildDate>",
           f"<itunes:author>{cdata(c['author'])}</itunes:author>",
           f"<itunes:summary>{cdata(c['description'])}</itunes:summary>",
           "<itunes:type>episodic</itunes:type>",
           f"<itunes:explicit>{c.get('explicit', 'false')}</itunes:explicit>",
           f'<itunes:category text="{e(c["category"])}"/>']
    if c.get("email"):
        out.append(f"<itunes:owner><itunes:name>{cdata(c['author'])}</itunes:name>"
                   f"<itunes:email>{e(c['email'])}</itunes:email></itunes:owner>")
    if c.get("image"):
        out.append(f'<itunes:image href="{e(c["image"])}"/>')
        out.append(f"<image><url>{e(c['image'])}</url><title>{cdata(c['title'])}</title>"
                   f"<link>{e(SHOW_URL)}</link></image>")
    for it in reversed(db["items"]):  # החדש ראשון
        out += ["<item>",
                f"<title>{cdata(it['title'])}</title>",
                f"<description>{cdata(it['description'])}</description>",
                f"<itunes:summary>{cdata(it['description'])}</itunes:summary>",
                f'<guid isPermaLink="false">{e(it["guid"])}</guid>',
                f"<pubDate>{e(it['pubDate'])}</pubDate>",
                f'<enclosure url="{e(it["audio"])}" length="{it["length"]}" type="audio/mpeg"/>',
                f"<itunes:duration>{e(it['duration'])}</itunes:duration>",
                "<itunes:explicit>false</itunes:explicit>",
                f"<itunes:episodeType>{e(it.get('episodeType', 'full'))}</itunes:episodeType>"]
        if it.get("image"):
            out.append(f'<itunes:image href="{e(it["image"])}"/>')
        out.append("</item>")
    out += ["</channel>", "</rss>", ""]
    FEED.parent.mkdir(exist_ok=True)
    FEED.write_text("\n".join(out), encoding="utf-8")
    (FEED.parent / ".nojekyll").write_text("")
    ET.fromstring(FEED.read_bytes())  # בדיקה שה-XML תקין
    log(f"נבנה {FEED} עם {len(db['items'])} פרקים")


if __name__ == "__main__":
    {"import": cmd_import, "add": cmd_add, "build": build}[sys.argv[1] if len(sys.argv) > 1 else "build"]()
