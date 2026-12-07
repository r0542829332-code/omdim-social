#!/usr/bin/env python3
"""
מכין סרטונים ליוטיוב מפרקי "עומדים על הרגליים" – בלי להעלות. ההעלאה נעשית ידנית או בשלב מאוחר יותר.

לכל פרק נוצרים בתיקייה yt/:
  NN_full.mp4   - סרטון מלא 1280x720: הכריכה, כותרת וגל קול לאורך כל הפרק
  NN_short.mp4  - Short אנכי של 45 שניות (1080x1920)
  NN.txt        - כותרת ותיאור מוכנים ליוטיוב (בלי הבטחות רפואיות, עם ההבהרה)

  python youtube_video.py plan [N]          - קבוצות פרקים בשביל matrix
  python youtube_video.py make "<guid,...>" - יוצר את הסרטונים לפרקים האלה
"""
import polite  # פניות מנומסות – ראו polite.py
import html
import utm
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

import post  # שימוש חוזר בסרטון הקצר הקיים (כריכה, גל קול וכותרת)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "yt"
FONT = ROOT / "Heebo.ttf"
HOME = "https://r0542829332-code.github.io/omdim-social/"
post.FONT = FONT
post.OUT = OUT


def items():
    db = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
    return [i for i in db["items"] if i.get("book") == "omdim"]


def cmd_plan(n="6"):
    g = [i["guid"] for i in items()]
    n = max(1, min(int(n), len(g)))
    print(json.dumps([",".join(g[k::n]) for k in range(n)]))


def stem(it):
    return f"s{it.get('season', 0)}e{int(it.get('episode', 0)):02d}"


def font(size, weight):
    f = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.BASIC)
    f.set_variation_by_name(weight)
    return f


def overlay_wide(title, path):
    W, H = 1280, 720
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    big, small = font(54, "Bold"), font(32, "Medium")

    def right(text, f, y, fill):
        vis = get_display(text)
        d.text((W - 60 - d.textlength(vis, font=f), y), vis, font=f, fill=fill, stroke_width=2, stroke_fill=(0, 0, 0, 160))

    right("ספר שמע · עומדים על הרגליים", small, 110, (255, 214, 140, 255))
    y = 170
    for line in post.wrap_rtl(d, title, big, 640)[:3]:
        right(line, big, y, (255, 255, 255, 255))
        y += 72
    right("רם שמריהו מנשה", small, y + 20, (230, 230, 230, 255))
    img.save(path)


def make_full(it, audio, cover):
    mp4 = OUT / f"{stem(it)}_full.mp4"
    ov = OUT / f"{stem(it)}_ov.png"
    overlay_wide(it["title"], ov)
    flt = ("[1:v]scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,boxblur=30:5,eq=brightness=-0.3[bg];"
           "[1:v]scale=420:420[fg];"
           "[0:a]showwaves=s=1160x150:mode=cline:draw=full:scale=sqrt:colors=#FFD68C:rate=15,format=rgba[wave];"
           "[bg][fg]overlay=60:90[a];[a][2:v]overlay=0:0[b];[b][wave]overlay=60:545,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(audio), "-loop", "1", "-i", str(cover),
                    "-loop", "1", "-i", str(ov), "-filter_complex", flt, "-map", "[v]", "-map", "0:a",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-r", "15",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-shortest", "-movflags", "+faststart", str(mp4)],
                   check=True)
    ov.unlink(missing_ok=True)


def meta(it):
    desc = re.sub(r"<br\s*/?>", "\n", it["description"])
    desc = re.sub(r"</p>\s*<p>", "\n\n", desc)
    desc = html.unescape(re.sub(r"<[^>]+>", "", desc)).strip()
    return (f"כותרת לסרטון המלא:\n{it['title']} | עומדים על הרגליים – ספר שמע\n\n"
            f"כותרת ל-Short:\n{it['title']} | עומדים על הרגליים #Shorts\n\n"
            f"תיאור:\n{desc}\n\nכל המפגשים: {utm.tag(HOME, 'youtube', 'episode')}\n\n#שיווי_משקל #מניעת_נפילות #צ׳יקונג #גיל_הזהב\n")


def get(url, tries=4):
    """הורדה עם ניסיונות חוזרים (קישורי ההורדה של GitHub נכשלים לפעמים לרגע)."""
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "omdim-yt"})
            with polite.urlopen(req, timeout=600) as r:
                return r.read()
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(10 * (n + 1))


def cmd_make(guids):
    want = set(filter(None, guids.split(",")))
    OUT.mkdir(exist_ok=True)
    for it in items():
        if it["guid"] not in want:
            continue
        print("מכין:", it["title"], flush=True)
        s = stem(it)
        audio, cover = OUT / f"{s}.mp3", OUT / f"{s}.jpg"
        try:
            audio.write_bytes(get(it["audio"]))
        except Exception as e:
            print("  ההורדה נכשלה:", e, flush=True)
            continue
        cover.write_bytes((ROOT / "cover.jpg").read_bytes())
        make_full(it, audio, cover)
        # Short: אותו סרטון קצר שמתפרסם בפייסבוק, 45 שניות מתוך הפרק
        post.http = lambda url, **kw: audio.read_bytes() if url == it["audio"] else get(url)
        short = post.make_video({"audio": it["audio"], "image": "", "title": it["title"]}, 0)
        short.rename(OUT / f"{s}_short.mp4")
        (OUT / f"{s}.txt").write_text(meta(it), encoding="utf-8")
        for p in (audio, cover, *OUT.glob("ep_000*")):
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["plan"]
    {"plan": cmd_plan, "make": cmd_make}[cmd](*args)
