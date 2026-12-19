#!/usr/bin/env python3
"""קטעים קצרים מוכנים מראש (אישר רם 19.12.2026): קטע אחד ביום מ-clips/<ספר>/ לפייסבוק (ריל), לאינסטגרם (ריל) וליוטיוב (Short).

הקטעים נחתכו ונבדקו מראש, ורם ראה אותם לפני שנכנסו לתור. כל קטע הוא קובץ mp4 ולצדו json עם הכיתוב.
- פוסט אחד ביום לכל היותר (clips_last_date), בנוסף ליצירה היומית הרגילה של plan.py.
- הכיתוב והסרטון כוללים גילוי שהקריינות נוצרה בבינה מלאכותית; ביוטיוב מסומן גם containsSyntheticMedia (דרך post.post_youtube).
- כל הפניות עוברות דרך polite.py (בתוך post.py). אין ניסיון חוזר אחרי פרסום שאולי הצליח.
- קטע שעלה בכל הרשתות נמחק מהתיקייה, כדי שהמאגר לא יתנפח.

מצבים:
  python clips_post.py next      – מדפיס את שם הקטע הבא (בשביל העלאה לכתובת ציבורית)
  python clips_post.py publish   – מפרסם את הקטע הבא
"""
import json, subprocess, sys
from pathlib import Path
import plan, post

ROOT = Path(__file__).resolve().parent
CLIPS = ROOT / "clips"


def targets():
    t = []
    if post.FB_PAGE_ID and post.FB_TOKEN:
        t.append("facebook")
    if post.IG_USER_ID and post.FB_TOKEN:
        t.append("instagram")
    if post.YT_CLIENT_ID and post.YT_CLIENT_SECRET and post.YT_REFRESH:
        t.append("youtube")
    return t


def pick(state, net):
    """הקטע הבא שעוד לא עלה ברשת הזו (כך רשת שנכשלה פעם לא עוצרת את האחרות)."""
    done = state.get("clips", {}).get(net, [])
    return next((m for m in sorted(CLIPS.glob("*/*.mp4")) if m.name not in done), None)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "next"
    state = post.load_state()
    nets = targets() or ["facebook", "instagram", "youtube"]
    picks = {n: pick(state, n) for n in nets}
    if mode == "next":  # הקטע של אינסטגרם צריך כתובת ציבורית
        print(picks.get("instagram") or "")
        return
    picks = {n: m for n, m in picks.items() if m}
    if not picks:
        post.log("אין קטעים בתור")
        return
    today = plan.today()
    if state.get("clips_last_date") == today:
        post.log("כבר עלה קטע היום – מדלג")
        return
    state["clips_last_date"] = today
    post.save_state(state)
    errors = []
    for n, mp4 in picks.items():
        meta = json.loads(mp4.with_suffix(".json").read_text(encoding="utf-8"))
        try:
            if n == "facebook":
                pid = post.post_facebook(mp4, meta["caption"])
            elif n == "instagram":
                pid = post.post_instagram(mp4, meta["caption"])
            else:
                pid = post.post_youtube(mp4, meta["title"], meta["caption"], yt_title=meta["yt_title"])
            state.setdefault("clips", {}).setdefault(n, []).append(mp4.name)
            plan.log(state, "clip", meta["title"], ok=[n])
            post.log(f"פורסם ב-{n}: {pid}")
        except Exception as e:
            errors.append(f"{n}: {mp4.name}: {e}")
            plan.log(state, "clip", meta["title"], bad=[n])
            post.log("שגיאה:", errors[-1])
        post.save_state(state)
    for mp4 in set(picks.values()):
        if all(mp4.name in state.get("clips", {}).get(n, []) for n in nets):
            subprocess.run(["git", "rm", "-q", str(mp4), str(mp4.with_suffix(".json"))], check=False)
    if errors:
        sys.exit("\n".join(errors))


if __name__ == "__main__":
    main()
