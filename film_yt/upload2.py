#!/usr/bin/env python3
"""מעלה ליוטיוב את פרקים 2 עד 11 המצוירים של "החותם האנושי", כל אחד מתוזמן ל-20:30 ביום אחר,
ומאגד אותם בפלייליסט אחד יחד עם פרק 1 (אישר רם 30.12.2026). רץ מ-film-yt2.yml.
עד 5 העלאות בכל ריצה, כדי לא לחרוג ממכסת ה-API היומית של יוטיוב. מה שכבר ב-result2.json מדלגים."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite
import hashlib, json, os, urllib.parse, urllib.request
from pathlib import Path
D = Path(__file__).resolve().parent
M = json.loads((D / "meta2.json").read_text(encoding="utf-8"))
FILES = json.loads((D / "files2.json").read_text(encoding="utf-8"))
RES = D / "result2.json"
res = json.loads(RES.read_text(encoding="utf-8")) if RES.exists() else {}
MAX = 5

def save(): RES.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
def err(e): return e.read().decode()[:400] if hasattr(e, "read") else str(e)[:400]

def dl(fid):
    u = f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
    with polite.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=300) as r:
        return r.read()

def token():
    body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    with polite.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=body), timeout=60) as r:
        return json.load(r)["access_token"]

def api(tok, url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
          headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8"})
    with polite.urlopen(req, timeout=60) as r:
        return json.load(r)

def add(tok, vid):
    pid = res.get("_playlist")
    if not pid: return
    done = res.setdefault("_in_playlist", [])
    if vid in done: return
    try:
        api(tok, "https://www.googleapis.com/youtube/v3/playlistItems?part=snippet",
            {"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
        done.append(vid)
    except Exception as e:
        res.setdefault("_errors", []).append("playlist " + vid + ": " + err(e))
    save()

pending = [it for it in M["items"] if not res.get(it["key"], {}).get("id")]
if not pending and res.get("_playlist"):
    print("הכול כבר עלה"); _sys.exit(0)
tok = token()
if not res.get("_playlist"):
    p = M["playlist"]
    try:
        r = api(tok, "https://www.googleapis.com/youtube/v3/playlists?part=snippet,status",
                {"snippet": {"title": p["title"], "description": p["desc"], "defaultLanguage": "he"}, "status": {"privacyStatus": "public"}})
        res["_playlist"] = r["id"]; save(); print("פלייליסט", r["id"])
    except Exception as e:
        res.setdefault("_errors", []).append("playlist create: " + err(e)); save()
add(tok, M["playlist"]["first"])
for it in M["items"]:
    if res.get(it["key"], {}).get("id"):
        add(tok, res[it["key"]]["id"])
n = 0
for it in pending:
    if n >= MAX: break
    k = it["key"]; f = FILES[k]
    data = b"".join(dl(p) for p in f["parts"])
    if hashlib.sha256(data).hexdigest() != f["sha256"]:
        res[k] = {"error": "הקובץ שהורד לא תואם"}; save(); print("לא תואם", k); continue
    status = {"privacyStatus": "private", "publishAt": it["publishAt"], "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    meta = {"snippet": {"title": it["title"][:100], "description": it["desc"][:4900], "categoryId": "24",
                        "defaultLanguage": "he", "defaultAudioLanguage": "he", "tags": it["tags"]}, "status": status}
    req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta).encode(), method="POST",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))})
    n += 1
    try:
        with polite.urlopen(req, timeout=60) as r:
            loc = r.headers["Location"]
        with polite.urlopen(urllib.request.Request(loc, data=data, method="PUT", headers={"Content-Type": "video/mp4"}), timeout=900) as r:
            vid = json.loads(r.read()).get("id")
        res[k] = {"id": vid, "publishAt": it["publishAt"]}; save()
        print("עלה", k, vid)
        if f.get("thumb") and vid:
            try:
                img = dl(f["thumb"])
                with polite.urlopen(urllib.request.Request(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                        data=img, method="POST", headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}), timeout=120) as r:
                    res[k]["thumb"] = "ok"
            except Exception as e:
                res[k]["thumb"] = err(e)
        add(tok, vid)
    except Exception as e:
        res[k] = {"error": err(e)}; print("שגיאה", k, res[k])
        if "quota" in res[k]["error"].lower(): save(); break
    save()
save()
