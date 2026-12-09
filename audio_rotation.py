"""הקראה מעגלית של ספרי השמע (ביקש רם 8.12.2026):
קטע לפי הסדר – ספר 1, ספר 2, ספר 3, ושוב ספר 1 – עד שכל ספר מסתיים.
כל יום ממשיכים מהספר שאחרי האחרון שהושלם, וממשיכים כל עוד נשארה מכסת הקראה (10 בקשות ביום).
ספר שאין לו כרגע קטע מוכן (למשל, פרקים שעוד לא נכתבו) – מדלגים עליו ועוברים לבא בתור.
כל קטע שהושלם נכנס מיד ל-incoming/ ומשם לפיד (ספוטיפיי, אפל, אמזון) ולפוסטים ברשתות.
"""
import json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).parent
STATE = ROOT / "audio_rotation.json"
# הסדר הקבוע של הספרים. ספר שלישי נכנס כאן כשרם בוחר אותו ושולח את הקובץ.
BOOKS = [
    ("רפואה בבית האדם", "refua/audio/refua_audio.py", "refua/audio/status.json", "ready"),
    ("זכות, לא בושה", "zchut/audio/zchut_audio.py", "zchut/audio/status.json", "approved"),
    ("נגע בעור", "books/audio_book.py nega", "books/nega/status.json", "ready"),  # נוספו 9.12.2026
    ("מילה שבונה", "books/audio_book.py mila", "books/mila/status.json", "ready"),
    ("היום שבו כולם יצאו לפנסיה", "books/audio_book.py pensia", "books/pensia/status.json", "ready"),
]
DAILY_CALLS = int(os.environ.get("DAILY_TTS_CALLS", "10"))  # המכסה החינמית של Gemini TTS (כ-10 ביום)


def parts(status_file):
    p = ROOT / status_file
    return json.loads(p.read_text(encoding="utf-8"))["parts"] if p.exists() else {}


def run(script, cmd, calls):
    env = dict(os.environ, TTS_MAX_CALLS=str(max(1, calls)))
    path, *args = script.split()
    r = subprocess.run([sys.executable, str(ROOT / path), *args, cmd], env=env, capture_output=True, text=True)
    print(r.stdout[-1500:], r.stderr[-1500:], flush=True)
    m = re.search(r"קטעים חדשים היום: (\d+)", r.stdout)
    return int(m.group(1)) if m else 0, r.stdout


def main():
    st = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"next": 0, "log": []}
    budget, skipped = DAILY_CALLS, 0
    while budget > 0 and skipped < len(BOOKS):
        i = st["next"] % len(BOOKS)
        name, script, status, ready = BOOKS[i]
        print(f"=== תורו של: {name} (נשארו {budget} בקשות הקראה היום)", flush=True)
        run(script, "prepare", 1)
        before = {k for k, v in parts(status).items() if v["status"] == "done"}
        if not any(v["status"] == ready for v in parts(status).values()):
            print(f"ל{name} אין כרגע קטע מוכן להקראה – עוברים לספר הבא", flush=True)
            st["next"] = i + 1; skipped += 1
            continue
        used, out = run(script, "tts", budget)
        budget -= max(used, 1)
        done_now = {k for k, v in parts(status).items() if v["status"] == "done"} - before
        if done_now:
            st["next"] = i + 1; skipped = 0
            st["log"] = (st.get("log", []) + [f"{name} {sorted(done_now)[0]}"])[-60:]
            print(f"הושלם קטע של {name}. הבא בתור: {BOOKS[st['next'] % len(BOOKS)][0]}", flush=True)
        else:
            print(f"הקטע של {name} יימשך מחר (המכסה היומית נוצלה או שההקראה נעצרה)", flush=True)
            break
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
