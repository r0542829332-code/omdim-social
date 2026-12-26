"""בדיקה ותיקון של פתיחות בהקראה של "זכות, לא בושה" (ביקש רם 26.12.2026:
"המילים הראשונות לא בעברית" בפרק 18).

python zchut/audio/fix_openings.py check [NN ...]   - בודק את 25 השניות הראשונות של כל קטע הקראה
      (NN_000.mp3, NN_001.mp3 ...) בזיהוי שפה מקומי (faster-whisper, בלי מכסת Gemini),
      ושומר את התוצאה ב-zchut/audio/opening_check.json. בלי מספרים - כל החלקים שהוקראו.
python zchut/audio/fix_openings.py trim NN ...        - חותך את הוראות ההקראה באנגלית מתחילת כל קטע חשוד (לפי
      opening_check.json), בודק שאחרי החיתוך הקטע מתחיל במילים של הטקסט, בונה את הפרק מחדש ושם ב-incoming/.
      DRY=1 - רק בודק ושומר trim_report.json, בלי להחליף כלום.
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


def decode_audio(path, sampling_rate=16000, start=0.0, dur=30):  # דרך ffmpeg (ה-decode של faster-whisper לא מסתדר עם av החדש)
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(start), "-i", str(path), "-t", str(dur), "-f", "s16le",
                          "-ac", "1", "-ar", str(sampling_rate), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def cmd_check(nums):
    from faster_whisper import WhisperModel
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


def hnorm(t):
    t = re.sub(r"[֑-ׇ]", "", t)
    t = re.sub(r"[^א-ת ]", " ", t)
    return [re.sub(r"[וי]", "", w) for w in t.split() if w]


def part_texts(n):
    """הטקסט של כל קטע, באותה חלוקה ש-tts_section עושה."""
    text = (A / "text" / f"{n}.txt").read_text(encoding="utf-8")
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out, cur = [], ""
    for p in paras:
        if len(cur) + len(p) > 2600 and cur:
            out.append(cur); cur = ""
        cur += p + "\n\n"
    if cur.strip(): out.append(cur)
    return out


def silences(path, start, dur):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(dur), "-i", str(path),
                        "-af", "silencedetect=noise=-35dB:d=0.25", "-f", "null", "-"], capture_output=True, text=True)
    st = [float(x) + start for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    en = [float(x) + start for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(st, en))


def find_cut(model, f):
    """נקודות חיתוך אפשריות: אחרי כל מילה מסוף ההוראות באנגלית, בשקט הראשון שאחריה. מנסים מהמוקדמת,
    והראשונה שאחריה הקטע מתחיל במילים של הטקסט - נבחרת (כך לא חותכים עברית אמיתית)."""
    audio = decode_audio(f, dur=60)
    segs, _ = model.transcribe(audio, language="en", word_timestamps=True, condition_on_previous_text=False)
    words = [w for s in segs for w in (s.words or [])]
    cuts = []
    for w in words:  # ההוראות נגמרות ב-"...between paragraphs and before headings."
        if w.start > 55:
            break
        if re.search(r"heading|paragraph|narrator|instruction|marker|pace|pause", w.word, re.I):
            sil = [x for x in silences(f, max(0, w.end - 0.3), 5) if x[1] > w.end]
            c = round((sil[0][1] - 0.12) if sil else w.end + 0.3, 2)
            if c not in cuts:
                cuts.append(c)
    return cuts


def cmd_trim(nums):
    from faster_whisper import WhisperModel
    dry = os.environ.get("DRY") == "1"
    st, _ = done_parts()
    chk = json.loads(CHECK.read_text(encoding="utf-8"))
    en_model = WhisperModel("small", device="cpu", compute_type="int8")
    he_model = WhisperModel(os.environ.get("WHISPER_MODEL", "ivrit-ai/whisper-large-v3-turbo-ct2"), device="cpu", compute_type="int8")
    report = {}
    inc = ROOT / "incoming"; inc.mkdir(exist_ok=True)
    for n in nums:
        w = WORK / f"trim_{n}"
        shutil.rmtree(w, ignore_errors=True); (w / "parts").mkdir(parents=True); (w / "new").mkdir()
        gh("release", "download", REL, "--pattern", f"{n}_*.mp3", "--dir", str(w / "parts"), "--clobber")
        texts = part_texts(n)
        parts = sorted(p for p in (w / "parts").glob(f"{n}_[0-9][0-9][0-9].mp3"))
        if len(parts) != len(texts):
            report[n] = {"ok": False, "why": f"{len(parts)} קטעים בשמע מול {len(texts)} בטקסט"}; continue
        ok, info, final = True, {}, []
        for i, f in enumerate(parts):
            if not chk.get(f.stem, {}).get("suspect"):
                final.append(f); continue
            cuts, good, tries = find_cut(en_model, f), False, []
            tmp = w / "new" / f"{f.stem}.wav"
            for cut in cuts:
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(cut), "-i", str(f), "-map", "0:a", "-ac", "1",
                                "-ar", "24000", str(tmp)], check=True)
                lang, prob, _ = en_model.detect_language(decode_audio(tmp, dur=6))
                if lang != "he" or prob < 0.6:
                    tries.append([cut, lang]); continue
                segs, _ = he_model.transcribe(decode_audio(tmp, dur=12), language="he", condition_on_previous_text=False)
                heard = " ".join(x.text.strip() for x in segs)
                want, got = hnorm(texts[i])[:4], hnorm(heard)[:10]
                hits = sum(1 for x in want if x in got)
                head = (want[0] in got[:3]) or (len(want) > 1 and want[1] in got[:3])  # בלי שארית אנגלית לפני הטקסט
                l2, p2, _ = en_model.detect_language(decode_audio(tmp, dur=2.5))
                tries.append([cut, lang, hits, head, l2])
                if hits >= 3 and head and l2 != "en":  # זיהוי שפה בקטע קצר מבלבל עברית עם שפות אחרות; העיקר שאין אנגלית
                    good = True
                    info[f.stem] = {"cut": cut, "lang": [lang, round(float(prob), 2)], "want": " ".join(want),
                                    "heard": heard[:160], "ok": True}
                    break
            if not good:
                info[f.stem] = {"ok": False, "why": "לא נמצאה נקודת חיתוך שעוברת בדיקה", "tries": tries}
            print(f.stem, "✓" if good else "✗", info[f.stem], flush=True)
            if not good:
                ok = False; continue
            out = w / "new" / f.name
            cov = ["-i", str(ROOT / "cover.jpg"), "-map", "0:a", "-map", "1:v", "-c:v", "copy", "-disposition:v", "attached_pic",
                   "-id3v2_version", "3", "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)",
                   "-metadata", "album=זכות, לא בושה", "-metadata", "artist=רם שמריהו מנשה"]
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp)] + cov + ["-ac", "1", "-b:a", "64k", str(out)], check=True)
            final.append(out)
        report[n] = {"ok": ok, "parts": info}
        if not ok or dry:
            continue
        pad = w / "pause.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.8",
                        "-b:a", "64k", str(pad)], check=True)
        lst = w / "list.txt"
        lst.write_text("".join(f"file '{p.resolve()}'\nfile '{pad.resolve()}'\n" for p in final))
        ep = w / f"{n}.mp3"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-map", "0:a",
                        "-af", "loudnorm=I=-19:TP=-3:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", str(ep)], check=True)
        # גיבוי של הקטעים המקוריים בשם שלא נתפס בהורדות של NN_*.mp3, ואז הקטעים החתוכים במקומם
        fixed = [p for p in final if p.parent.name == "new"]
        for p in fixed:
            bak = w / f"orig-{p.name}"; shutil.copy(w / "parts" / p.name, bak)
            gh("release", "upload", REL, str(bak), "--clobber")
        gh("release", "upload", REL, *map(str, fixed), "--clobber")
        shutil.copy(ep, inc / f"zchut_{n}.mp3")
        (inc / f"zchut_{n}.json").write_text(json.dumps(
            {"book": "zchut", "n": int(n), "title": f"זכות, לא בושה – {st['parts'][n]['title']}", "replace": "v2"},
            ensure_ascii=False), encoding="utf-8")
        print(f"חלק {n}: נחתך, נבנה מחדש ומוכן להחלפה בפיד", flush=True)
    (A / "trim_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("סיכום:", {k: v["ok"] for k, v in report.items()})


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
    {"check": cmd_check, "trim": cmd_trim, "redo": cmd_redo}[sys.argv[1]](sys.argv[2:])
