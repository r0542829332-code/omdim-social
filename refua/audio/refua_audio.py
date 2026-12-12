"""ספר השמע "רפואה בבית האדם" - קטע אחד ביום (ביקש רם 8.12.2026).

הספר מחולק לפי plan.json לקטעים באורך פרק (בערך 3 עד 10 דקות, כמו המפגשים של "עומדים על הרגליים").
בכל יום:
  prepare - אם אין קטע שמחכה להקראה: Gemini קורא את עמודי הקטע הבא מתוך book.pdf והופך אותם לטקסט נקי להקראה
            (מילה במילה, טבלאות כמשפטים). בדיקת ביטחון: רוב המילים בטקסט חייבות להופיע גם בעמודים עצמם.
  tts     - Gemini TTS מקריא את הקטע (עד TTS_MAX_CALLS בקשות ביום, ממשיך מחר מאיפה שעצר),
            והקטע המוכן נשלח לתיקייה incoming/ ומשם לפיד (ספוטיפיי, אפל, אמזון) ולפוסט היומי ברשתות.
מצבים (status.json): ready = הטקסט מוכן ומחכה להקראה, done = הוקרא ונשלח לפיד.
"""
import base64, html, io, json, os, re, shutil, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path

A = Path(__file__).parent
ROOT = A.parents[1]
sys.path.insert(0, str(ROOT))
import polite  # פניות מנומסות – ראו polite.py
import books_info

PLAN = A / "plan.json"
STATUS = A / "status.json"
TEXT = A / "text"
WORK = A / "work"
PDF = A / "book.pdf"
COVER = ROOT / "refua" / "cover.jpg"
REL = "refua-audio"
BOOK = "רפואה בבית האדם"
OLD_NAME = "בית בריא, גוף בריא"  # השם הקודם של הספר, שמופיע עדיין בקובץ
BOOK_URL = "https://bookpod.co.il/book/%D7%A8%D7%A4%D7%95%D7%90%D7%94-%D7%91%D7%91%D7%99%D7%AA-%D7%94%D7%90%D7%93%D7%9D-34565"
COVER_SRC = "https://storage.googleapis.com/bookpod-public-images/cover-previews/34565/1795029335608-d13b2723-front.png"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest"]
CLOSING = ("המידע בספר נועד להעשרה בלבד ואינו מחליף ייעוץ רפואי.\n\n"
           "אם הקטע הזה עזר לכם, אשמח שתדרגו את הפודקאסט בספוטיפיי או באפל פודקאסטס, "
           "ותשתפו אותו עם מי שזה יכול לעזור לו. "
           + books_info.recommend_sentence("refua") + " תודה, ונתראה בקטע הבא.")


def load():
    return json.loads(STATUS.read_text(encoding="utf-8")) if STATUS.exists() else {"parts": {}}


def save(st):
    STATUS.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def plan():
    return json.loads(PLAN.read_text(encoding="utf-8"))


def sub_pdf(pages):
    from pypdf import PdfReader, PdfWriter
    r, w = PdfReader(str(PDF)), PdfWriter()
    for p in pages:
        w.add_page(r.pages[p - 1])
    buf = io.BytesIO(); w.write(buf)
    raw = " ".join(r.pages[p - 1].extract_text() or "" for p in pages)
    return buf.getvalue(), raw


def words(t):
    t = re.sub(r"[֑-ׇ]", "", t)
    return {re.sub(r"[וי]", "", w) for w in re.findall(r"[א-ת]{3,}", t)}


PROMPT = ("לפניך עמודים מתוך ספר עיון בעברית. הכן מהם טקסט להקראה בספר שמע.\n"
          "כללים:\n"
          "1. העתק את הטקסט מילה במילה, לפי סדר הקריאה. אל תוסיף, אל תשמיט ואל תשנה שום משפט.\n"
          "2. טבלה: הפוך כל שורה למשפט אחד או שניים, עם כל המידע שבשורה, לפי הסדר.\n"
          "3. השמט: מספרי עמודים, סמלים ואימוג'י, כותרות של טבלאות סימנים, הפניות למספרי עמודים, כתובות אינטרנט וקודי QR.\n"
          "4. מספרים, אחוזים ויחידות: כתוב אותם כך שיהיה קל להקריא (למשל \"בין 40 ל-60 אחוז\").\n"
          "5. כל כותרת בשורה נפרדת. בין פסקאות שורה ריקה.\n"
          "6. בלי סימני עיצוב (בלי כוכביות, בלי סולמיות), בלי הקדמה משלך ובלי הערות. רק הטקסט.")


def gemini_text(pdf_bytes):
    body = json.dumps({"contents": [{"parts": [
        {"inlineData": {"mimeType": "application/pdf", "data": base64.b64encode(pdf_bytes).decode()}},
        {"text": PROMPT}]}], "generationConfig": {"temperature": 0}}).encode()
    last = None
    for model in MODELS:
        for attempt in range(3):
            try:
                r = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", body,
                    {"Content-Type": "application/json", "x-goog-api-key": GEMINI_KEY})
                d = json.load(polite.urlopen(r, timeout=300))
                t = "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).strip()
                if t:
                    return t
            except urllib.error.HTTPError as e:
                last = f"{model}: HTTP {e.code} {e.read().decode()[:300]}"
                print(last)
                if e.code in (400, 401, 403):
                    break
                time.sleep(30 * (attempt + 1))
            except Exception as e:
                last = f"{model}: {e}"; print(last); time.sleep(20)
    raise RuntimeError(f"Gemini לא החזיר טקסט: {last}")


def cmd_prepare():
    st = load()
    if any(v["status"] == "ready" for v in st["parts"].values()):
        print("יש קטע שמחכה להקראה - לא מכינים חדש"); return
    intro_f = A / "intro.txt"
    if "00" not in st["parts"] and intro_f.exists():  # קטע היכרות לפני הקטעים (ביקש רם 12.12.2026)
        TEXT.mkdir(parents=True, exist_ok=True)
        (TEXT / "00.txt").write_text(intro_f.read_text(encoding="utf-8").strip() + "\n", encoding="utf-8")
        st["parts"]["00"] = {"title": "היכרות: על מה הספר ולמי הוא מתאים", "status": "ready", "trailer": True}
        save(st)
        print("הוכן קטע היכרות"); return
    for seg in plan():
        if seg["n"] in st["parts"]:
            continue
        pdf_bytes, raw = sub_pdf(seg["pages"])
        text = gemini_text(pdf_bytes).replace(OLD_NAME, BOOK)
        text = re.sub(r"[*#`]+", "", text)
        text = re.sub(r"https?://\S+", "", text)
        src, got = words(raw), words(text)
        overlap = len(got & src) / max(1, len(got))
        cover = len(got & src) / max(1, len(src))
        print(f"קטע {seg['n']}: {len(text)} תווים, התאמה למקור {overlap:.0%}, כיסוי {cover:.0%}")
        if overlap < 0.8 or cover < 0.7:
            sys.exit(f"הטקסט של קטע {seg['n']} לא תואם מספיק לעמודים בספר - לא מקריאים. ננסה שוב מחר.")
        intro = f"{BOOK}, מאת רם שמריהו מנשה."
        if seg.get("part"):
            intro += f"\n\n{seg['part']}."
        TEXT.mkdir(parents=True, exist_ok=True)
        (TEXT / f"{seg['n']}.txt").write_text(f"{intro}\n\n{text.strip()}\n\n{CLOSING}\n", encoding="utf-8")
        st["parts"][seg["n"]] = {"title": seg["title"], "status": "ready"}
        save(st)
        print("הוכן קטע", seg["n"], ":", seg["title"]); return
    print("כל הקטעים של הספר כבר הוכנו")


def ensure_cover():
    """כריכה מרובעת (1400x1400) מתוך הכריכה בבוקפוד, בשביל הפיד והסרטונים."""
    if COVER.exists():
        return
    from PIL import Image, ImageFilter
    img = Image.open(io.BytesIO(polite.urlopen(COVER_SRC, timeout=60).read())).convert("RGB")
    S = 1400
    bg = img.resize((S, S)).filter(ImageFilter.GaussianBlur(40)).point(lambda v: int(v * 0.6))
    h = S - 120; w = int(img.width * h / img.height)
    bg.paste(img.resize((w, h)), ((S - w) // 2, 60))
    COVER.parent.mkdir(parents=True, exist_ok=True)
    bg.save(COVER, quality=90)


def gh(*args, check=True):
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=check)


def cmd_tts():
    st = load()
    todo = [k for k, v in sorted(st["parts"].items()) if v["status"] == "ready"]
    if not todo:
        print("אין קטע שמחכה להקראה"); return
    n = todo[0]
    title = st["parts"][n]["title"]
    ensure_cover()
    for d in ("parts", "audio", "work", "sections"):
        (WORK / d).mkdir(parents=True, exist_ok=True)
    shutil.copy(TEXT / f"{n}.txt", WORK / "sections" / f"{n}.txt")
    shutil.copy(COVER, WORK / "cover.jpg")
    if gh("release", "view", REL, check=False).returncode != 0:
        gh("release", "create", REL, "--title", f"{BOOK} – קטעי הקראה", "--notes", "קטעי ביניים של ההקראה")
    gh("release", "download", REL, "--pattern", f"{n}_*.mp3", "--dir", str(WORK / "parts"), "--clobber", check=False)
    before = {p.name for p in (WORK / "parts").glob("*.mp3")}
    env = dict(os.environ, GEMINI_KEY=GEMINI_KEY, ALBUM=BOOK)
    r = subprocess.run([sys.executable, str(ROOT / "zchut" / "audio" / "tts_section.py"), f"sections/{n}.txt"],
                       cwd=WORK, env=env, capture_output=True, text=True)
    print(r.stdout[-500:], r.stderr[-1500:])
    new = [p for p in (WORK / "parts").glob("*.mp3") if p.name not in before]
    if new:
        gh("release", "upload", REL, *map(str, new), "--clobber")
    print(f"קטעים חדשים היום: {len(new)}")
    out = WORK / "audio" / f"{n}.mp3"
    if not out.exists():
        print("ההקראה תמשיך מחר (המכסה היומית נוצלה)"); return
    ep_title = f"{BOOK} – {title}"
    desc = (f"<p>{html.escape(title)} – מתוך ספר השמע \"{BOOK}: המדריך המשולב לריפוי הבית והגוף בעזרת צ'יגונג "
            "וחמשת היסודות\" מאת רם שמריהו מנשה. איך מצב הבית משפיע על הבריאות, ומה אפשר לתקן בבית ובגוף.</p>"
            f"<p>הספר המודפס: <a href=\"{BOOK_URL}\">bookpod.co.il</a> · פרקים לדוגמה במתנה: "
            "<a href=\"https://r0542829332-code.github.io/omdim-social/refua/\">להורדה</a></p>"
            "<p>⭐ אם הקטע עזר לכם, אשמח לדירוג בספוטיפיי או באפל פודקאסטס.</p>"
            "<p>המידע נועד להעשרה בלבד ואינו מחליף ייעוץ רפואי. לפני תרגול גופני, ובכל בעיה רפואית, יש להתייעץ עם רופא.</p>")
    inc = ROOT / "incoming"; inc.mkdir(exist_ok=True)
    shutil.copy(out, inc / f"refua_{n}.mp3")
    (inc / f"refua_{n}.json").write_text(json.dumps({"book": "refua", "n": int(n), "title": ep_title, "description": desc, "episodeType": "trailer" if n == "00" else "full"},
                                                     ensure_ascii=False), encoding="utf-8")
    st["parts"][n]["status"] = "done"
    st["parts"][n]["done_at"] = time.strftime("%Y-%m-%d")
    save(st)
    print("הוקרא במלואו ונשלח לפיד:", ep_title)


if __name__ == "__main__":
    {"prepare": cmd_prepare, "tts": cmd_tts}[sys.argv[1]]()
