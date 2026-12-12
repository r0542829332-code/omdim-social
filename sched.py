"""מתזמן אמין: GitHub מאחר בשעות (ולפעמים מדלג) על תזמונים קבועים, ולכן תזמון אחד שרץ כל ~20 דקות
בודק מה הגיע זמנו לפי שעון ישראל ומפעיל כל פעולה פעם אחת ביום. המצב נשמר ב-stats/sched_state.json."""
import datetime, json, subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent
ST = ROOT / "stats" / "sched_state.json"
# (קובץ, שעה:דקה שעון ישראל, ימים בשבוע: 0=שני ... 6=ראשון, או None לכל יום, עד כמה שעות איחור עוד מריצים)
JOBS = [
    ("stats.yml", "07:41", None, 12),
    ("report.yml", "08:13", None, 6),
    ("goodnews.yml", "11:47", None, 6),       # אחרי שהכתיבה וההקראה של הבוקר מסתיימות (ב-10:01 התנגש בהן ב-Gemini)
    ("zchut.yml", "10:03", None, 12),           # מיד אחרי איפוס המכסה היומית של Gemini (10:00 שעון ישראל)
    ("audio-rotation.yml", "10:07", None, 8),  # הקראה מעגלית: ספר 1, ספר 2, ספר 3... (ביקש רם 8.12.2026)
    ("transcribe.yml", "12:07", None, 8),     # תמלול יומי אחרי ההקראה (workflow_run לא נדלק כשהפיד מופעל אוטומטית)
    ("content.yml", "10:37", (0, 2, 4, 6), 8),  # יום כן יום לא - פחות כמות, יותר איכות (ביקש רם 9.12.2026)
    ("episode-pages.yml", "14:23", None, 9),
    ("bluesky.yml", "18:13", (6, 1, 3), 5),      # ראשון, שלישי, חמישי
    ("post.yml", "18:17", None, 5),
    ("weekly-qa.yml", "18:27", (2,), 5),        # רביעי
    ("ig-hanukkah.yml", "19:41", None, 4),
    ("yt-improve.yml", "20:47", None, 3),       # אחרי ההעלאות של היום, כדי לא לגזול מכסה
    ("health.yml", "07:37", (6,), 12),          # ראשון
    ("weekly.yml", "08:23", (6,), 12),          # ראשון
]


def tick():
    now = datetime.datetime.now(ZoneInfo("Asia/Jerusalem"))
    st = json.loads(ST.read_text(encoding="utf-8")) if ST.exists() else {}
    today = now.date().isoformat()
    for wf, hm, days, late in JOBS:
        if not (ROOT / ".github" / "workflows" / wf).exists():
            continue
        if days is not None and now.weekday() not in days:
            continue
        h, m = map(int, hm.split(":"))
        due = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if now < due or st.get(wf) == today:
            continue
        if (now - due).total_seconds() > late * 3600:
            print("דילוג (מאוחר מדי היום):", wf); st[wf] = today; continue
        r = subprocess.run(["gh", "workflow", "run", wf, "--ref", "main"], capture_output=True, text=True)
        print("הופעל:" if r.returncode == 0 else "נכשל:", wf, r.stderr.strip()[:200])
        if r.returncode == 0:
            st[wf] = today
            import time; time.sleep(75)  # לא מפעילים כמה פעולות באותה דקה (Gemini חוסם עומס רגעי)
    ST.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    # כמה שניות עד הפעולה הבאה שעוד לא רצה היום
    waits = []
    for wf, hm, days, late in JOBS:
        if days is not None and now.weekday() not in days or st.get(wf) == today:
            continue
        h, m = map(int, hm.split(":"))
        due = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if due > now:
            waits.append((due - now).total_seconds())
    return min(waits) if waits else None


def save():
    subprocess.run("git add stats/sched_state.json && (git diff --cached --quiet || (git commit -qm 'מתזמן' && "
                   "(git pull --rebase -q || true) && git push -q))", shell=True)


def main():
    """רץ כ-5.5 שעות: מפעיל כל פעולה בשעה שלה, ובסוף מפעיל את עצמו מחדש (שרשרת), כי התזמון של GitHub לא אמין."""
    import time
    start = time.time()
    LIMIT = 5.5 * 3600
    while True:
        wait = tick()
        save()
        left = LIMIT - (time.time() - start)
        if left < 120:
            break
        nap = min(wait + 30 if wait else 1800, 1800, left - 60)
        print(f"ממתין {int(nap // 60)} דקות", flush=True)
        time.sleep(max(60, nap))
    r = subprocess.run(["gh", "workflow", "run", "scheduler.yml", "--ref", "main"], capture_output=True, text=True)
    print("שרשרת: הופעל מחדש" if r.returncode == 0 else "שרשרת נכשלה: " + r.stderr[:200])


if __name__ == "__main__":
    main()
