#!/usr/bin/env python3
"""
מכין מפגש שלם לפרסום בפיד: מחבר את קטעי המפגש (NN_000.mp3, NN_001.mp3, ...) לקובץ אחד עם הכריכה,
ושם אותו ב-incoming/ יחד עם קובץ פרטים. אחרי git push, הפעולה "עדכון פיד הפודקאסט" מוסיפה אותו לפיד.

  python session.py NN <תיקיית הקטעים> "<שם המפגש>" [cover.jpg]

דוגמה: python session.py 14 parts "מפגש 14: נפלתי, קמתי"
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def published_sections():
    db = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
    return {i["section"] for i in db["items"] if i.get("section")}


def main():
    nn, parts_dir, name = sys.argv[1].zfill(2), Path(sys.argv[2]), sys.argv[3]
    cover = Path(sys.argv[4]) if len(sys.argv) > 4 else ROOT / "cover.jpg"
    if int(nn) <= 13:
        sys.exit(f"מפגש {nn} כבר פורסם בעבר בספוטיפיי - לא מפרסמים שוב")
    if nn in published_sections():
        sys.exit(f"מפגש {nn} כבר בפיד")
    parts = sorted(parts_dir.glob(f"{nn}_*.mp3"))
    if not parts:
        sys.exit(f"לא נמצאו קטעים של מפגש {nn} בתיקייה {parts_dir}")
    out_dir = ROOT / "incoming"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{nn}.mp3"
    title = name  # בלי שם הספר בכותרת (כללי Apple); שם הספר נשמר במטא-דאטה של הקובץ
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        for p in parts:
            f.write(f"file '{p.resolve()}'\n")
        lst = f.name
    # מחברים בלי קידוד מחדש, ומוסיפים את הכריכה כתמונת הקובץ
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-i", str(cover), "-map", "0:a", "-map", "1:v", "-c", "copy",
                    "-disposition:v", "attached_pic", "-id3v2_version", "3",
                    "-metadata", f"title={title}", "-metadata", "album=עומדים על הרגליים",
                    "-metadata", "artist=רם שמריהו מנשה", str(out)], check=True)
    (out_dir / f"{nn}.json").write_text(json.dumps({"section": nn, "title": title}, ensure_ascii=False),
                                         encoding="utf-8")
    print(f"מוכן: {out} ({len(parts)} קטעים, {out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
