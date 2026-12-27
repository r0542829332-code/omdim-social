"""ספר השמע "זכות, לא בושה" - הכנה, אישור של רם, הקראה ופרסום (ביקש רם 4.12.2026).

מצבים לכל חלק (status.json):
  pending   - הטקסט מוכן ב-text/NN.txt ומחכה שיישלח לרם במייל (המשימה היומית של Claude שולחת)
  emailed   - נשלח לרם, מחכים לתשובה "מאשר" או לתיקונים
  approved  - רם אישר (או תוקן לפי בקשתו) - מוכן להקראה
  done      - הוקרא ונשלח לפיד (ספוטיפיי ושאר הרשתות)

python zchut/audio/zchut_audio.py prepare   - מכין את החלק הבא כשאין חלק שמחכה לאישור
python zchut/audio/zchut_audio.py tts       - מקריא את החלק המאושר הראשון (עד TTS_MAX_CALLS בקשות ביום), ממשיך מחר מאיפה שעצר
"""
import html, json, os, re, shutil, subprocess, sys
from pathlib import Path

A = Path(__file__).parent
ROOT = A.parents[1]
STATUS = A / "status.json"
TEXT = A / "text"
WORK = A / "work"
REL = "zchut-audio"
HOME = "https://r0542829332-code.github.io/omdim-social/"


def load():
    return json.loads(STATUS.read_text(encoding="utf-8")) if STATUS.exists() else {"parts": {}}


def save(st):
    STATUS.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def chapters():
    """הפרקים לפי הסדר: (כותרת, טקסט). בלי רשימת המקורות שבסוף."""
    src = (ROOT / "zchut" / "content.txt").read_text(encoding="utf-8")
    src = src.split("\n## מקורות")[0]
    out, cur = [], None
    for line in src.splitlines():
        if line.startswith("# "):
            cur = [line[2:].strip(), []]; out.append(cur)
        elif cur:
            cur[1].append(line)
    res, seen = [], set()
    for t, b in out:
        body = "\n".join(b)
        if not body.strip() or t in seen:
            continue  # כותרת כפולה בלי טקסט (למשל "אחרית דבר" שמופיעה פעמיים)
        seen.add(t); res.append((t, body))
    # פרקים 30-31 קיימים רק בספר המודפס - נכנסים להקראה לפני אחרית דבר (ביקש רם 27.12.2026)
    extra = A / "extra_chapters.md"
    if extra.exists():
        add, cur = [], None
        for line in extra.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                cur = [line[2:].strip(), []]; add.append(cur)
            elif cur:
                cur[1].append(line)
        add = [(t, "\n".join(b)) for t, b in add if t not in seen]
        i = next((k for k, (t, _) in enumerate(res) if t.startswith("אחרית דבר")), len(res))
        res[i:i] = add
    return res


def to_speech(title, body):
    """טקסט נקי להקראה: בלי סימני עיצוב, טבלאות כמשפטים."""
    lines, rows = [title, ""], []
    for l in body.splitlines():
        l = l.rstrip()
        if l.startswith("|"):
            cells = [c.strip() for c in l.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            rows.append(", ".join(c for c in cells if c) + ".")
            continue
        if rows:
            lines += rows + [""]; rows = []
        l = re.sub(r"\*\*(.+?)\*\*", r"\1", l)
        l = re.sub(r"^#{2,}\s*", "", l)
        l = re.sub(r"^>\s*", "", l)
        l = re.sub(r"^[-•]\s+", "", l)
        l = re.sub(r"https?://\S+", "", l)
        lines.append(l)
    if rows:
        lines += rows
    text = "\n\n".join(l for l in lines if l.strip())  # פסקה לכל שורה, כדי שההקראה תתחלק לקטעים
    text = text.strip() + "\n"
    return text


def cmd_prepare():
    st = load()
    active = [k for k, v in st["parts"].items() if v["status"] in ("pending", "emailed")]
    if active:
        print("יש חלק שמחכה לאישור של רם:", active); return
    chs = chapters()
    done_titles = {v["title"] for v in st["parts"].values()}
    total_ch = [t for t, _ in chs if t.startswith("פרק")]
    for t, body in chs:
        if t in done_titles:
            continue
        if t.startswith("אחרית דבר") and any(x not in done_titles for x in total_ch):
            continue  # אחרית דבר רק בסוף
        n = f"{len(st['parts']) + 1:02d}"
        TEXT.mkdir(parents=True, exist_ok=True)
        sys.path.insert(0, str(ROOT))
        import books_info
        (TEXT / f"{n}.txt").write_text(to_speech(t, body).rstrip() + "\n\n" + books_info.recommend_sentence("zchut") + "\n", encoding="utf-8")
        st["parts"][n] = {"title": t, "status": "approved"}  # בלי שלב אישור: קטע ביום אוטומטי (ביקש רם 8.12.2026)
        save(st)
        print("הוכן חלק", n, ":", t); return
    print("כל הפרקים שנכתבו עד עכשיו כבר הוכנו להקראה")


def gh(*args, check=True):
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=check)


def cmd_tts():
    st = load()
    todo = [k for k, v in sorted(st["parts"].items()) if v["status"] == "approved"]
    if not todo:
        print("אין חלק מאושר להקראה"); return
    n = todo[0]
    title = st["parts"][n]["title"]
    WORK.mkdir(exist_ok=True)
    for d in ("parts", "audio", "work", "sections"):
        (WORK / d).mkdir(exist_ok=True)
    shutil.copy(TEXT / f"{n}.txt", WORK / "sections" / f"{n}.txt")
    shutil.copy(ROOT / "cover.jpg", WORK / "cover.jpg")
    if gh("release", "view", REL, check=False).returncode != 0:
        gh("release", "create", REL, "--title", "זכות, לא בושה – קטעי הקראה", "--notes", "קטעי ביניים של ההקראה")
    gh("release", "download", REL, "--pattern", f"{n}_*.mp3", "--dir", str(WORK / "parts"), "--clobber", check=False)
    before = {p.name for p in (WORK / "parts").glob("*.mp3")}
    env = dict(os.environ, GEMINI_KEY=os.environ["GEMINI_API_KEY"], ALBUM="זכות, לא בושה")
    r = subprocess.run([sys.executable, str(A / "tts_section.py"), f"sections/{n}.txt"], cwd=WORK, env=env,
                       capture_output=True, text=True)
    print(r.stdout[-500:], r.stderr[-1500:])
    new = [p for p in (WORK / "parts").glob("*.mp3") if p.name not in before]
    if new:
        gh("release", "upload", REL, *map(str, new), "--clobber")
    print(f"קטעים חדשים היום: {len(new)}")
    out = WORK / "audio" / f"{n}.mp3"
    if not out.exists():
        print("ההקראה תמשיך מחר (המכסה היומית נוצלה)"); return
    num = re.match(r"פרק (\d+)", title)
    ep_title = f"זכות, לא בושה – {title}"
    desc = (f"<p>{html.escape(title)} – מתוך ספר השמע \"זכות, לא בושה – המדריך הפשוט לסל שיקום\" מאת רם שמריהו מנשה: "
            "מדריך פשוט, צעד אחר צעד, לזכויות בסל השיקום של משרד הבריאות.</p>"
            f"<p>הספר המלא לקריאה חינם: <a href=\"{HOME}zchut/\">{HOME}zchut/</a></p>"
            "<p>המידע כללי ואינו ייעוץ רפואי או משפטי. במצוקה רגשית: ער\"ן 1201.</p>")
    inc = ROOT / "incoming"; inc.mkdir(exist_ok=True)
    shutil.copy(out, inc / f"zchut_{n}.mp3")
    (inc / f"zchut_{n}.json").write_text(json.dumps({"book": "zchut", "n": int(n), "title": ep_title, "description": desc},
                                                     ensure_ascii=False), encoding="utf-8")
    st["parts"][n]["status"] = "done"
    save(st)
    print("הוקרא במלואו ונשלח לפיד:", ep_title)


if __name__ == "__main__":
    {"prepare": cmd_prepare, "tts": cmd_tts}[sys.argv[1]]()
