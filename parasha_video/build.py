#!/usr/bin/env python3
"""Build the parasha pilot video: align subtitles to narration, scene images (or placeholders), burn Hebrew subs."""
import json, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import random
W, H = 1920, 1080
PV = Path(__file__).parent
WORK = Path(sys.argv[1])            # folder with voice1.wav voice2.wav and optional images/pNN.png
S = json.loads((PV / "script.json").read_text(encoding="utf-8"))
FONT = str(PV / "Heebo.ttf")
LEAD, GAP, TAIL = 1.2, 0.9, 2.5
LABELS = ["תערוכת הטכנולוגיה", "משה ואהרן", "מקוצר רוח ומעבודה קשה", "המטה והחרטומים",
          "אצבע אלוהים", "אזהרת הברד", "ראש חודש שבט", "מה רק אני יכול להגיד?"]

def dur(f): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]))
def silences(f):
    o = subprocess.run(["ffmpeg", "-i", str(f), "-af", "silencedetect=noise=-35dB:d=0.3", "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", o)]; en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", o)]
    return list(zip(st, en))

def phrases(text):
    out = []
    for line in text.split("\n"):
        for p in re.split(r"(?<=[,.?:])\s+", line.strip()):
            if p: out.append(p)
    return out

def align(scenes, wav, offset):
    """returns list of (start,end,text) and scene (start,end)"""
    ph, sc_idx = [], []
    for i, s in enumerate(scenes):
        for p in phrases(s["text"]): ph.append(p); sc_idx.append(i)
    sil = silences(wav); d = dur(wav)
    speech_start = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    speech_end = sil[-1][0] if sil and sil[-1][1] > d - 0.05 else d
    total = sum(len(p) for p in ph); cum = 0; bounds = []; used = -1
    mids = [((a + b) / 2, i) for i, (a, b) in enumerate(sil) if a > speech_start + 0.2 and b < speech_end - 0.2]
    for p in ph[:-1]:
        cum += len(p); est = speech_start + (speech_end - speech_start) * cum / total
        cand = [(abs(m - est), m, i) for m, i in mids if i > used and abs(m - est) < 2.5]
        if cand: _, m, used = min(cand); bounds.append(m)
        else: bounds.append(max(est, bounds[-1] + 0.5 if bounds else est))
    edges = [speech_start] + bounds + [speech_end]
    subs = [(edges[k] + offset, edges[k + 1] + offset, ph[k]) for k in range(len(ph))]
    scene_t = {}
    for (a, b, _), i in zip(subs, sc_idx):
        scene_t.setdefault(i, [a, b]); scene_t[i][1] = b
    return subs, [scene_t[i] for i in sorted(scene_t)]

def merge(subs, maxlen=44):
    out = []
    for a, b, t in subs:
        if out and (out[-1][1] - out[-1][0] < 1.8 or len(out[-1][2]) < 16) and len(out[-1][2]) + len(t) + 1 <= maxlen \
           and not out[-1][2].endswith((".", "?")):
            pa, pb, pt = out[-1]; out[-1] = (pa, b, pt + " " + t)
        else: out.append((a, b, t))
    return out

def clean(t):
    t = re.sub(r"[,.]$", "", t.strip())
    return "\n".join(l + "\u200f" for l in wrap(t).split("\n"))

def norm_chars(t):
    return re.sub(r"[^א-ת]", "", re.sub(r"[ךםןףץ]", lambda m: "כמנפצ"["ךםןףץ".index(m.group())], t))

def align_words(scenes, words, offset):
    """מיפוי כל ביטוי בתסריט לזמני המילים שזוהו בקריינות (faster-whisper)"""
    import difflib
    ph, sc_idx = [], []
    for i, s in enumerate(scenes):
        for p in phrases(s["text"]): ph.append(p); sc_idx.append(i)
    ref, spans = "", []
    for p in ph:
        a = len(ref); ref += norm_chars(p); spans.append((a, len(ref)))
    hyp, ht = "", []
    for st, en, w in words:
        c = norm_chars(w)
        for k in range(len(c)):
            ht.append(st + (en - st) * k / max(len(c), 1)); hyp += c[k]
    ht.append(words[-1][1]) if words else None
    tmap = [None] * (len(ref) + 1)
    for bl in difflib.SequenceMatcher(None, ref, hyp, autojunk=False).get_matching_blocks():
        for k in range(bl.size): tmap[bl.a + k] = ht[bl.b + k]
    known = [i for i, t in enumerate(tmap[:-1]) if t is not None]
    def at(i):  # interpolate
        if tmap[i] is not None: return tmap[i]
        lo = max([k for k in known if k < i], default=None); hi = min([k for k in known if k > i], default=None)
        if lo is None: return tmap[hi] if hi is not None else 0
        if hi is None: return tmap[lo]
        return tmap[lo] + (tmap[hi] - tmap[lo]) * (i - lo) / (hi - lo)
    starts = [at(a) for a, b in spans]
    subs = []
    for k, p in enumerate(ph):
        a = starts[k] - 0.08
        b = starts[k + 1] - 0.1 if k + 1 < len(ph) else (words[-1][1] + 0.3)
        subs.append((a + offset, max(b, a + 0.6) + offset, p))
    scene_t = {}
    for (a, b, _), i in zip(subs, sc_idx):
        scene_t.setdefault(i, [a, b]); scene_t[i][1] = b
    return subs, [scene_t[i] for i in sorted(scene_t)]

def wrap(t, n=38):
    if len(t) <= n: return t
    words, best = t.split(), None
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        sc = max(len(a), len(b))
        if best is None or sc < best[0]: best = (sc, a + "\n" + b)
    return best[1]

def ts(x):
    h, m = int(x // 3600), int(x % 3600 // 60); s = x % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")

def placeholder(i, out):
    random.seed(i)
    img = Image.new("RGB", (W, H)); px = img.load()
    teal, amber = (18, 58, 64), (196, 132, 58)
    cx, cy = random.randint(500, 1400), random.randint(300, 700)
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            d = ((x - cx) ** 2 + ((y - cy) * 1.6) ** 2) ** .5 / 1300
            t = max(0, min(1, 1 - d))
            c = tuple(int(teal[k] + (amber[k] - teal[k]) * t * t) for k in range(3))
            for dx in (0, 1):
                for dy in (0, 1):
                    if x + dx < W and y + dy < H: px[x + dx, y + dy] = c
    img = img.filter(ImageFilter.GaussianBlur(6)); dr = ImageDraw.Draw(img)
    f1 = ImageFont.truetype(FONT, 92); f2 = ImageFont.truetype(FONT, 34)
    dr.text((W / 2, H / 2 - 60), LABELS[i], font=f1, fill=(250, 236, 210), anchor="mm", direction="rtl")
    dr.text((W / 2, H / 2 + 40), "פרשת וארא", font=f2, fill=(230, 215, 190), anchor="mm", direction="rtl")
    dr.text((W / 2, 140), f"ציור זמני {i+1} – יוחלף בציור מ-Gemini", font=f2, fill=(235, 220, 195), anchor="mt", direction="rtl")
    img.save(out)

def main():
    v1, v2 = WORK / "voice1_clean.wav", WORK / "voice2_clean.wav"
    d1, d2 = dur(v1), dur(v2)
    wj = WORK / "words.json"
    if wj.exists():
        W_ = json.loads(wj.read_text(encoding="utf-8"))
        s1, t1 = align_words(S["scenes"][:4], W_["voice1_clean.wav"], LEAD)
        s2, t2 = align_words(S["scenes"][4:], W_["voice2_clean.wav"], LEAD + d1 + GAP)
        print("subtitle timing: word timestamps")
    else:
        s1, t1 = align(S["scenes"][:4], v1, LEAD)
        s2, t2 = align(S["scenes"][4:], v2, LEAD + d1 + GAP)
    subs, st = merge(s1) + merge(s2), t1 + t2
    total = LEAD + d1 + GAP + d2 + TAIL
    # scene cut points: midpoint between scenes
    cuts = [0.0] + [(st[i][1] + st[i + 1][0]) / 2 for i in range(len(st) - 1)] + [total]
    srt = "\n".join(f"{k+1}\n{ts(a)} --> {ts(b - 0.05)}\n{clean(t)}\n" for k, (a, b, t) in enumerate(subs))
    (WORK / "vaera_subtitles_he.srt").write_text(srt, encoding="utf-8")
    # audio
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", str(LEAD), "-i", "anullsrc=r=24000:cl=mono",
        "-i", str(v1), "-f", "lavfi", "-t", str(GAP), "-i", "anullsrc=r=24000:cl=mono", "-i", str(v2),
        "-f", "lavfi", "-t", str(TAIL), "-i", "anullsrc=r=24000:cl=mono",
        "-filter_complex", "[0][1][2][3][4]concat=n=5:v=0:a=1,loudnorm=I=-16:TP=-1.5[a]", "-map", "[a]", "-ar", "48000",
        "-c:a", "aac", "-b:a", "160k", str(WORK / "voice_full.m4a")], check=True)
    # video segments
    imgs = WORK / "images"; tmp = WORK / "tmp"; tmp.mkdir(exist_ok=True); lst = []
    for i in range(len(st)):
        src = imgs / S["scenes"][i]["img"]
        real = src.exists()
        if not real:
            src = tmp / f"ph{i+1}.png"; placeholder(i, src)
        d = cuts[i + 1] - cuts[i]; fr = int(round(d * 25)); seg = tmp / f"seg{i+1}.mp4"
        z = "min(zoom+0.0004,1.12)" if i % 2 == 0 else "if(eq(on,0),1.12,max(zoom-0.0004,1))"
        vf = (f"scale=3840:-2,zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={fr}:s={W}x{H}:fps=25,"
              f"fade=t=in:st=0:d=0.6,fade=t=out:st={max(d-0.6,0):.2f}:d=0.6")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(src), "-vf", vf, "-frames:v", str(fr),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20", str(seg)], check=True)
        lst.append(f"file '{seg}'")
    (tmp / "list.txt").write_text("\n".join(lst))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-c", "copy", str(tmp / "video.mp4")], check=True)
    style = "FontName=Heebo,FontSize=17,PrimaryColour=&H00FFFFFF,OutlineColour=&H00202020,BorderStyle=1,Outline=1.6,Shadow=0.8,MarginV=38,Bold=1"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp / "video.mp4"), "-i", str(WORK / "voice_full.m4a"),
        "-vf", f"subtitles={WORK / 'vaera_subtitles_he.srt'}:fontsdir={PV}:force_style='{style}'",
        "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest",
        "-movflags", "+faststart", str(WORK / "vaera_pilot.mp4")], check=True)
    print("scenes:", [f"{a:.1f}-{b:.1f}" for a, b in zip(cuts, cuts[1:])], "total", round(total, 1), "subs", len(subs))

main()
