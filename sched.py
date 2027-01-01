"""מתזמן אמין: GitHub מאחר בשעות (ולפעמים מדלג) על תזמונים קבועים, ולכן תזמון אחד שרץ כל ~20 דקות
בודק מה הגיע זמנו לפי שעון ישראל ומפעיל כל פעולה פעם אחת ביום. המצב נשמר ב-stats/sched_state.json."""
import datetime, json, subprocess
import plan
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent
ST = ROOT / "stats" / "sched_state.json"
# (קובץ, שעה:דקה שעון ישראל, ימים בשבוע: 0=שני ... 6=ראשון, או None לכל יום, עד כמה שעות איחור עוד מריצים)
JOBS = [
    ("stats.yml", "07:41", None, 12),
    ("challenge.yml#livriut", "08:00", None, 3),  # "לבריאות": ההודעה היומית ב-08:00 (23.12.2026); ההרצה השעתית של האתגר משלימה אם צריך
    ("report.yml", "08:13", None, 6),
    ("journal.yml", "07:58", None, 12),        # יומן מדדים ופעולות: רושם את אתמול; בראשון שולח את קובץ ה-Word (ביקש רם 23.12.2026)
    # התוכנית היומית לכל הנכסים: plan.py (16.12.2026). בוקר – חדשה טובה; ערב – יצירה אחת.
    ("book-reminder.yml", "09:03", (6, 0, 1, 2, 3, 4), 8),  # תזכורת לרם: פוסט על ספר (16.12.2026)
    ("book-reminder.yml#2", "21:03", (5,), 2),    # בשבת – במוצאי שבת
    ("goodnews.yml", "10:02", None, 6),         # ראשונה אחרי איפוס המכסה היומית של Gemini (10:00), לפני הכתיבה וההקראה שמסיימות אותה
    ("goodnews.yml#2", "13:47", None, 4),       # ניסיון שני: משלים רק מה שלא עלה בבוקר; אם הכול עלה – לא עושה כלום
    ("zchut.yml", "10:12", None, 12),           # כתיבה, אחרי החדשה הטובה
    ("ai-channel-voice.yml", "10:06", None, 3),  # חד-פעמי 31.12.2026: קריינות סרטון 1 של "כותבים בקלות" אחרי תיקוני דקדוק ושם חדש (ראו on_day)
    ("audio-rotation.yml", "10:20", None, 8),  # הקראה מעגלית: ספר 1, ספר 2, ספר 3... (ביקש רם 8.12.2026)
    ("release-queue.yml", "10:37", None, 8),   # פרק אחד ביום מהתור (החותם האנושי, 16.12.2026)
    ("transcribe.yml", "12:07", None, 8),     # תמלול יומי אחרי ההקראה (workflow_run לא נדלק כשהפיד מופעל אוטומטית)
    ("episode-pages.yml", "14:23", None, 9),
    # ("clips.yml", "15:07", None, 5),          # מושהה 20.12.2026: "החותם האנושי" יוקלט מחדש אחרי תיקון הספר
    ("bluesky.yml", "18:03", None, 5),           # ציטוט אחד ביום
    ("content.yml", "18:17", plan.CARD_DAYS, 5),  # כרטיס יצירה
    ("post.yml", "18:37", None, 5),             # קטע מספר שמע (בימי כרטיס – רק ליוטיוב)
    ("book-shorts.yml", "19:27", None, 5),       # שורט ליוטיוב מפוסט הספר של היום, רק ביום עם פוסט שנקבע לתאריך (ביקש רם 1.1.2027)
    ("weekly-qa.yml", "19:07", (plan.QA_DAY,), 4),  # רביעי: היצירה של טלגרם ו-Threads
    ("forever.yml", "20:00", None, 3),         # פוסט פוראוור לטלגרם, 27.12.2026–2.1.2027 (ביקש רם 26.12.2026)
    ("yt-improve.yml", "20:47", None, 3),       # אחרי ההעלאות של היום, כדי לא לגזול מכסה
    ("health.yml", "07:37", (6,), 12),          # ראשון
    ("weekly.yml", "08:23", (6,), 12),          # ראשון
    ("link-check.yml", "09:33", (6,), 12),      # ראשון: בדיקת קישורים שבועית, דוח בטלגרם (ביקש רם 25.12.2026)
]


def on_day(wf, days, now):
    """האם הפעולה רצה היום. בשבוע ההשקה (plan.LAUNCH) כרטיס היצירה רץ בכל יום."""
    if wf == "ai-channel-voice.yml":  # רץ רק ביום אחד, כדי לא לגזול מכסת קול מספרי השמע
        return now.date().isoformat() == "2026-12-31"
    if wf == "book-shorts.yml":
        return plan.pinned_today() and now.weekday() != 5
    if wf == "content.yml" and (plan.launch_day() or plan.pinned_today()):  # גם ביום עם פוסט שנקבע לתאריך (27.12.2026)
        return True
    return days is None or now.weekday() in days


def tick():
    now = datetime.datetime.now(ZoneInfo("Asia/Jerusalem"))
    st = json.loads(ST.read_text(encoding="utf-8")) if ST.exists() else {}
    today = now.date().isoformat()
    for wf, hm, days, late in JOBS:
        if not (ROOT / ".github" / "workflows" / wf.split("#")[0]).exists():
            continue
        if not on_day(wf, days, now):
            continue
        h, m = map(int, hm.split(":"))
        due = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if now < due or st.get(wf) == today:
            continue
        if (now - due).total_seconds() > late * 3600:
            print("דילוג (מאוחר מדי היום):", wf); st[wf] = today; continue
        r = subprocess.run(["gh", "workflow", "run", wf.split("#")[0], "--ref", "main"], capture_output=True, text=True)
        print("הופעל:" if r.returncode == 0 else "נכשל:", wf, r.stderr.strip()[:200])
        if r.returncode == 0:
            st[wf] = today
            import time; time.sleep(75)  # לא מפעילים כמה פעולות באותה דקה (Gemini חוסם עומס רגעי)
    ST.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    # כמה שניות עד הפעולה הבאה שעוד לא רצה היום
    waits = []
    for wf, hm, days, late in JOBS:
        if not on_day(wf, days, now) or st.get(wf) == today:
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
