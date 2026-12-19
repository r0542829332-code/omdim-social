#!/usr/bin/env python3
"""המהדורה החדשה של "עומדים על הרגליים" (תרגול יומי, 24 שבועות) – עונה 9 בפודקאסט. ביקש רם 19.12.2026.
מחבר את קטעי ההקראה של מפגש (NN_000.mp3, NN_001.mp3, ...) לקובץ אחד עם הכריכה, ושם אותו ב-incoming/
יחד עם קובץ פרטים. אחרי git push, הפעולה "עדכון פיד הפודקאסט" מוסיפה אותו לפיד (ספוטיפיי, אפל, אמזון),
והפוסט היומי בפייסבוק ובאינסטגרם מפרסם אותו בתורו.

  python books/omdim2/publish.py NN <תיקיית הקטעים> "<שם המפגש>"
"""
import html, json, subprocess, sys, tempfile, uuid
from pathlib import Path

A = Path(__file__).resolve().parent
ROOT = A.parents[1]
CFG = json.loads((A / "book.json").read_text(encoding="utf-8"))
SLUG = A.name
CHALLENGE = "https://r0542829332-code.github.io/omdim-social/challenge/"
TOTAL = 34


def main():
    nn, parts_dir, name = sys.argv[1].zfill(2), Path(sys.argv[2]), sys.argv[3].strip()
    guid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{SLUG}/{int(nn)}"))
    db = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
    if any(i["guid"] == guid for i in db["items"]):
        sys.exit(f"מפגש {nn} של המהדורה החדשה כבר בפיד")
    parts = sorted(parts_dir.glob(f"{nn}_*.mp3"))
    if not parts:
        sys.exit(f"לא נמצאו קטעים של מפגש {nn} בתיקייה {parts_dir}")
    out_dir = ROOT / "incoming"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{SLUG}_{nn}.mp3"
    title = f"{CFG['title']} – {name}"
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        for p in parts:
            f.write(f"file '{p.resolve()}'\n")
        lst = f.name
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-i", str(A / "cover.jpg"), "-map", "0:a", "-map", "1:v", "-c", "copy",
                    "-disposition:v", "attached_pic", "-id3v2_version", "3",
                    "-metadata", f"title={title}", "-metadata", f"album={CFG['title']}",
                    "-metadata", "artist=רם שמריהו מנשה", "-metadata", f"track={int(nn) + 1}", str(out)], check=True)
    e = html.escape
    desc = (f"<p>{e(name)} – פרק {int(nn) + 1} מתוך {TOTAL} בספר השמע \"{e(CFG['full'])}\" מאת רם שמריהו מנשה, במהדורה החדשה. "
            f"{e(CFG['about'])}</p>"
            f"<p>📚 הספרים של רם שמריהו מנשה בבוקפוד: <a href=\"{e(CFG['url'])}\">bookpod.co.il</a> · "
            f"🌱 אתגר 21 יום, בחינם: <a href=\"{CHALLENGE}\">להצטרפות</a></p>"
            "<p>⭐ אם הפרק עזר לכם, אשמח לדירוג בספוטיפיי או באפל פודקאסטס.</p>"
            f"<p>{e(CFG['closing'])} הקריינות נוצרה בקול סינתטי.</p>")
    (out_dir / f"{SLUG}_{nn}.json").write_text(json.dumps({"book": SLUG, "n": int(nn), "title": title, "description": desc,
                                                           "episodeType": "full"}, ensure_ascii=False), encoding="utf-8")
    print(f"מוכן: {out} ({len(parts)} קטעים, {out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
