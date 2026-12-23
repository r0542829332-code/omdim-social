#!/usr/bin/env python3
"""
תמלול פרקי "עומדים על הרגליים" לעברית, בחינם, על המכונה של GitHub Actions (faster-whisper).

  python transcribe.py plan [N]          - מדפיס JSON של עד N קבוצות פרקים שעוד אין להם תמלול (בשביל matrix)
  python transcribe.py run "<guid,guid>" - מתמלל את הפרקים האלה ושומר ל-docs/transcripts/<guid>.vtt + .txt
  python transcribe.py index             - בונה דף HTML לכל תמלול ודף מרכז docs/transcripts/index.html

המודל: ivrit-ai/whisper-large-v3-turbo-ct2 (מותאם לעברית). אפשר להחליף עם WHISPER_MODEL.
תמלול אוטומטי עלול לכלול טעויות, וזה כתוב גם בדפי התמלול.
"""
import polite
import books_info
import urllib.parse  # פניות מנומסות – ראו polite.py
import html
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "transcripts"
MODEL = os.environ.get("WHISPER_MODEL", "ivrit-ai/whisper-large-v3-turbo-ct2")
HOME = "https://r0542829332-code.github.io/omdim-social/"


def items():
    db = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
    return [i for i in db["items"] if i.get("book") not in ("zchut", None)]  # רפואה בבית האדם: תמלול + עמוד מאמר לכל קטע (8.12.2026)


def todo():
    return [i for i in items() if not (OUT / f"{i['guid']}.vtt").exists()]


def cmd_plan(n="8"):
    t = [i["guid"] for i in todo()]
    n = max(1, min(int(n), len(t) or 1))
    groups = [",".join(t[k::n]) for k in range(n) if t[k::n]]
    print(json.dumps(groups))


def ts(sec, sep="."):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def download(url, path, tries=4):
    """הורדה עם ניסיונות חוזרים (קישורי ההורדה של GitHub נכשלים לפעמים לרגע)."""
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "omdim-transcribe"})
            with polite.urlopen(req, timeout=600) as r:
                path.write_bytes(r.read())
            return True
        except Exception as e:
            print(f"  ניסיון {n + 1}: {e}", flush=True)
            time.sleep(10 * (n + 1))
    return False


def cmd_run(guids):
    import numpy
    from faster_whisper import WhisperModel
    want = set(filter(None, guids.split(",")))
    model = WhisperModel(MODEL, device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = ROOT / "work"
    tmp.mkdir(exist_ok=True)
    for it in items():
        if it["guid"] not in want:
            continue
        print("מתמלל:", it["title"], flush=True)
        mp3 = tmp / f"{it['guid']}.mp3"
        if not download(it["audio"], mp3):
            print("  ההורדה נכשלה, ננסה בריצה הבאה", flush=True)
            continue
        wav = mp3.with_suffix(".raw")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", "16000",
                        "-f", "f32le", str(wav)], check=True)
        audio = numpy.frombuffer(wav.read_bytes(), dtype=numpy.float32)  # בלי PyAV (גרסאות חדשות לא תואמות)
        segs, _ = model.transcribe(audio, language="he", beam_size=5, vad_filter=True,
                                   condition_on_previous_text=False)
        vtt, txt = ["WEBVTT", ""], []
        for s in segs:
            text = s.text.strip()
            if not text:
                continue
            vtt += [f"{ts(s.start)} --> {ts(s.end)}", text, ""]
            txt.append(text)
        (OUT / f"{it['guid']}.vtt").write_text("\n".join(vtt), encoding="utf-8")
        (OUT / f"{it['guid']}.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
        mp3.unlink(missing_ok=True)
        wav.unlink(missing_ok=True)


PAGE = """<!DOCTYPE html>
<html lang="he" dir="rtl"><head><script async src="https://www.googletagmanager.com/gtag/js?id=G-SBTMXW0SRL"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config","G-SBTMXW0SRL");document.addEventListener("click",function(e){{var a=e.target.closest&&e.target.closest("a");if(!a)return;var h=a.href||"",v=h.indexOf("flpil.co.il")>-1?"forever_click":h.indexOf("bookpod.co.il")>-1?"bookpod_click":"";if(v)try{{gtag("event",v,{{transport_type:"beacon",link_url:h}})}}catch(_){{}}}});</script><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="article"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:url" content="{canon}"><meta property="og:image" content="{home}og.jpg"><meta property="og:locale" content="he_IL"><meta name="twitter:card" content="summary_large_image">{head}
<style>body{{margin:0;font-family:Heebo,Arial,sans-serif;background:#f7f4ee;color:#1f2a24;line-height:1.75;font-size:19px}}
.wrap{{max-width:760px;margin:0 auto;padding:24px 16px 60px}}a{{color:#2f6b4f}}h1{{font-size:28px;line-height:1.3}}
.note{{color:#5b6b61;font-size:16px}}li{{margin:6px 0}}audio{{width:100%}}</style></head>
<body><div class="wrap">{body}
<p style="background:#fff3d6;border:2px solid #f2b632;border-radius:12px;padding:12px 16px;margin:18px 0"><b>📩 רוצים לקבל את המפגשים החדשים במייל?</b> פעם בשבוע, בלי ספאם, אפשר להסיר בכל רגע. <a href="https://r0542829332-code.github.io/omdim-social/subscribe/"><b>להרשמה בלחיצה</b></a></p>
<p class="note">התרגול אינו מחליף ייעוץ רפואי. אם יש לכם בעיה רפואית, התייעצו עם הרופא לפני שמתחילים.</p>
<p class="note"><a href="{home}">לדף הבית של "עומדים על הרגליים"</a> · <a href="https://bookpod.co.il/book/%D7%A2%D7%95%D7%9E%D7%93%D7%99%D7%9D-%D7%A2%D7%9C-%D7%94%D7%A8%D7%92%D7%9C%D7%99%D7%9D-34836">לספר המודפס בבוקפוד</a> · <a href="https://open.spotify.com/playlist/5VSE3M9XYJgpyexes8HXko">להאזנה בספוטיפיי</a></p></div></body></html>
"""


def norm_faq(faq):
    """שאלות ותשובות תמיד כרשימת {q, a}. מקבל גם רשימת מחרוזות לסירוגין (שאלה, תשובה) ומדלג על כל צורה אחרת."""
    if not isinstance(faq, list):
        return []
    if faq and all(isinstance(x, str) for x in faq):
        return [{"q": q, "a": a} for q, a in zip(faq[0::2], faq[1::2]) if q.strip() and a.strip()]
    return [f for f in faq if isinstance(f, dict) and f.get("q") and f.get("a")]


def cmd_index():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for it in items():
        txt = OUT / f"{it['guid']}.txt"
        if not txt.exists():
            continue
        e = html.escape
        paras = "".join(f"<p>{e(l)}</p>" for l in txt.read_text(encoding="utf-8").splitlines() if l.strip())
        name = f"{it['guid']}.html"
        sj = OUT / f"{it['guid']}.summary.json"
        sm = json.loads(sj.read_text(encoding="utf-8")) if sj.exists() else {}
        sm["faq"] = norm_faq(sm.get("faq"))  # 23.12.2026: סיכום אחד הגיע עם שאלות ותשובות כרשימת מחרוזות והפיל את כל השמירה
        bk = books_info.get(it.get("book"))
        extra, head, desc = "", "", f"תמלול מלא של {it['title']} מתוך ספר השמע {bk['name']}: {bk['about']}"
        ld = {"@context": "https://schema.org", "@type": "PodcastEpisode", "name": it["title"], "url": f"{HOME}transcripts/{name}",
              "associatedMedia": {"@type": "MediaObject", "contentUrl": it["audio"]},
              "partOfSeries": {"@type": "PodcastSeries", "name": bk["name"], "url": HOME},
              "author": {"@type": "Person", "name": "רם שמריהו מנשה"}, "inLanguage": "he"}
        if sm.get("summary"):
            desc = sm["summary"][:300]
            ld["description"] = sm["summary"]
            pts = "".join(f"<li>{e(x)}</li>" for x in sm.get("points", []))
            faq = "".join(f"<h3>{e(f['q'])}</h3><p>{e(f['a'])}</p>" for f in sm.get("faq", []) if f.get("q"))
            extra = (f"<h2>על מה הפרק</h2><p>{e(sm['summary'])}</p>" + (f"<h2>עיקרי הפרק</h2><ul>{pts}</ul>" if pts else "")
                     + (f"<h2>שאלות ותשובות</h2>{faq}" if faq else ""))
            if sm.get("faq"):
                head += '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "FAQPage",
                    "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                                   for f in sm["faq"] if f.get("q")]}, ensure_ascii=False).replace("</", "<\\/") + "</script>"
        head += '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"
        body = (f"<h1>{e(it['title'])}</h1>"
                f"<p class=\"note\">מתוך ספר השמע \"{e(bk['name'])}\" מאת רם שמריהו מנשה – {e(bk['about'])}</p>"
                f"<audio controls preload=\"none\" src=\"{e(it['audio'])}\"></audio>"
                f"<p><a href=\"https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob\">🎧 להאזנה בספוטיפיי</a> · "
                f"<a href=\"{e(bk['store'])}\">📚 הספר המלא בבוקפוד</a> · <a href=\"{e(bk['gift'])}\">🎁 פרקים לדוגמה במתנה</a> · "
                f"<a href=\"https://wa.me/?text={urllib.parse.quote(it['title'] + ' – ' + bk['name'] + ' 🎧 ' + HOME + 'transcripts/' + name + '?utm_source=whatsapp&utm_medium=share')}\" target=\"_blank\" rel=\"noopener\">💬 שלחו לחבר בוואטסאפ</a></p>{extra}"
                f"<h2>תמלול הפרק</h2><p class=\"note\">התמלול נעשה אוטומטית ועלול לכלול טעויות.</p>{paras}"
                f"<p><a href=\"index.html\">לכל הפרקים</a></p>")
        (OUT / name).write_text(PAGE.format(title=e(f"{it['title']} | {bk['name']} – ספר שמע"),
                                            desc=e(desc), head=head,
                                            canon=f"{HOME}transcripts/{name}", body=body, home=HOME), encoding="utf-8")
        rows.append((bk["name"], f"<li><a href=\"{name}\">{e(it['title'])}</a></li>"))
    groups = {}
    for bn, li in rows:
        groups.setdefault(bn, []).append(li)
    body = ("<h1>כל הקטעים – ספרי השמע של רם שמריהו מנשה</h1>"
            "<p class=\"note\">התמלולים נעשו אוטומטית ועלולים לכלול טעויות.</p>"
            + "".join(f"<h2>{html.escape(bn)}</h2><ol>{''.join(lis)}</ol>" for bn, lis in groups.items())
            + ("" if rows else "<p>התמלולים בדרך.</p>"))
    (OUT / "index.html").write_text(PAGE.format(title="תמלולים – ספרי השמע של רם שמריהו מנשה", desc="תמלולים ותקצירים של קטעי ספרי השמע: עומדים על הרגליים, רפואה בבית האדם, נגע בעור, מילה שבונה ועוד.",
                                                canon=f"{HOME}transcripts/", body=body, home=HOME, head=""), encoding="utf-8")
    write_sitemap()
    print(f"דפי תמלול: {len(rows)}")


def write_sitemap():
    """מפת אתר ו-robots.txt, כדי שגוגל ימצא את דף הבית ואת כל דפי התמלול."""
    import datetime
    docs = ROOT / "docs"
    today = datetime.date.today().isoformat()
    urls = [HOME, f"{HOME}links/", f"{HOME}book-production/", f"{HOME}books/", f"{HOME}zchut/", f"{HOME}refua/", f"{HOME}nega/", f"{HOME}mila/", f"{HOME}pensia/", f"{HOME}dr-savta/", f"{HOME}goodnews/", f"{HOME}lectures/", f"{HOME}subscribe/", f"{HOME}transcripts/", f"{HOME}challenge/", f"{HOME}livriut/", f"{HOME}articles/", f"{HOME}apps/", f"{HOME}365/", f"{HOME}google-tools/"] + [f"{HOME}articles/{d.name}/" for d in sorted((ROOT / "docs" / "articles").glob("*")) if d.is_dir()] + [f"{HOME}books/{d.name}/" for d in sorted((ROOT / "docs" / "books").glob("*")) if d.is_dir()] + [f"{HOME}transcripts/{p.name}" for p in sorted(OUT.glob("*.html")) if p.name != "index.html"]
    body = "".join(f"<url><loc>{html.escape(u)}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    (docs / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + body + "</urlset>\n", encoding="utf-8")
    (docs / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {HOME}sitemap.xml\n", encoding="utf-8")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["plan"]
    {"plan": cmd_plan, "run": cmd_run, "index": cmd_index}[cmd](*args)
