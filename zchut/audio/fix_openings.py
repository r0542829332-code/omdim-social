"""בדיקה ותיקון של פתיחות בהקראה של "זכות, לא בושה" (ביקש רם 26.12.2026:
"המילים הראשונות לא בעברית" בפרק 18).

python zchut/audio/fix_openings.py check [NN ...]   - בודק את 25 השניות הראשונות של כל קטע הקראה
      (NN_000.mp3, NN_001.mp3 ...) בזיהוי שפה מקומי (faster-whisper, בלי מכסת Gemini),
      ושומר את התוצאה ב-zchut/audio/opening_check.json. בלי מספרים - כל החלקים שהוקראו.
python zchut/audio/fix_openings.py redo NN[:i,j] ... - מקליט מחדש את הקטעים שסומנו (ברירת מחדל: הקטע הראשון),
      בונה את הפרק מחדש ושם אותו ב-incoming/ להחלפה באותו פרק בפיד (אותו GUID, בלי פרק כפול).
"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

A = Path(__file__).parent
ROOT = A.parents[1]
REL = "zchut-audio"
WORK = A / "fixwork"
CHECK = A / "opening_check.json"


def gh(*args, check=True):
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=check)


def done_parts():
    st = json.loads((A / "status.json").read_text(encoding="utf-8"))
    return st, [k for k, v in sorted(st["parts"].items()) if v["status"] == "done"]


def cmd_check(nums):
    import numpy as np
    from faster_whisper import WhisperModel

    def decode_audio(path, sampling_rate=16000):  # דרך ffmpeg (ה-decode של faster-whisper לא מסתדר עם av החדש)
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-t", "30", "-f", "s16le", "-ac", "1",
                              "-ar", str(sampling_rate), "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    st, parts = done_parts()
    nums = nums or parts
    dl = WORK / "check"; dl.mkdir(parents=True, exist_ok=True)
    for n in nums:
        gh("release", "download", REL, "--pattern", f"{n}_*.mp3", "--dir", str(dl), "--clobber", check=False)
    model = WhisperModel("small", device="cpu", compute_type="int8")
    out = {}
    for f in sorted(dl.glob("*.mp3")):
        audio = decode_audio(str(f), sampling_rate=16000)[: 16000 * 25]
        wins = []
        for s in range(0, 24, 6):  # חלונות של 6 שניות - כדי לתפוס גם משפט קצר באנגלית בהתחלה
            seg = audio[16000 * s: 16000 * (s + 6)]
            if len(seg) < 16000 * 2:
                break
            lang, prob, _ = model.detect_language(seg)
            wins.append([s, lang, round(float(prob), 2)])
        segs, _ = model.transcribe(audio, language=None, condition_on_previous_text=False)
        text = " ".join(x.text.strip() for x in segs)
        bad = any(l != "he" and p >= 0.5 for _, l, p in wins) or len(re.findall(r"[A-Za-z]{3,}", text)) >= 3
        out[f.stem] = {"suspect": bad, "windows": wins, "text": text[:400]}
        print(f.stem, "חשוד" if bad else "תקין", wins, text[:200], flush=True)
    CHECK.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("חשודים:", [k for k, v in out.items() if v["suspect"]])


def cmd_redo(specs):
    st, _ = done_parts()
    inc = ROOT / "incoming"; inc.mkdir(exist_ok=True)
    for spec in specs:
        n, _, idx = spec.partition(":")
        idx = [int(i) for i in idx.split(",")] if idx else [0]
        w = WORK / n
        shutil.rmtree(w, ignore_errors=True)
        for d in ("parts", "audio", "work", "sections"):
            (w / d).mkdir(parents=True)
        shutil.copy(A / "text" / f"{n}.txt", w / "sections" / f"{n}.txt")
        shutil.copy(ROOT / "cover.jpg", w / "cover.jpg")
        gh("release", "download", REL, "--pattern", f"{n}_*.mp3", "--dir", str(w / "parts"), "--clobber")
        for i in idx:
            (w / "parts" / f"{n}_{i:03d}.mp3").unlink(missing_ok=True)
        env = dict(os.environ, GEMINI_KEY=os.environ["GEMINI_API_KEY"], ALBUM="זכות, לא בושה",
                   TTS_MAX_CALLS=os.environ.get("TTS_MAX_CALLS", "6"))
        r = subprocess.run([sys.executable, str(A / "tts_section.py"), f"sections/{n}.txt"], cwd=w, env=env,
                           capture_output=True, text=True)
        print(r.stdout[-800:], r.stderr[-3000:])
        issues = (w / "issues.log").read_text() if (w / "issues.log").exists() else ""
        fresh = [w / "parts" / f"{n}_{i:03d}.mp3" for i in idx]
        if r.returncode != 0 or not (w / "audio" / f"{n}.mp3").exists():
            print(f"חלק {n}: ההקראה מחדש לא הושלמה (אולי נגמרה המכסה היומית) - לא מחליפים כלום"); continue
        if any(f"{n} chunk {i}:" in issues for i in idx):
            print(f"חלק {n}: הקטע החדש לא עבר בדיקה - לא מחליפים כלום\n{issues}"); continue
        gh("release", "upload", REL, *map(str, fresh), "--clobber")
        shutil.copy(w / "audio" / f"{n}.mp3", inc / f"zchut_{n}.mp3")
        (inc / f"zchut_{n}.json").write_text(json.dumps(
            {"book": "zchut", "n": int(n), "title": f"זכות, לא בושה – {st['parts'][n]['title']}", "replace": "v2"},
            ensure_ascii=False), encoding="utf-8")
        print(f"חלק {n}: הוקלט מחדש ומוכן להחלפה בפיד")


if __name__ == "__main__":
    {"check": cmd_check, "redo": cmd_redo}[sys.argv[1]](sys.argv[2:])
