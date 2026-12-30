#!/usr/bin/env python3
"""מעלה ליוטיוב את פרק 1 המצויר של "החותם האנושי" ו-4 שורטים (אישר רם 30.12.2026). רץ מ-film-yt.yml.
הקבצים מגיעים מתיקייה זמנית בדרייב (קישור שנמחק אחרי ההעלאה). לא מעלה פעמיים: מה שכבר ב-result.json מדלגים."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite
import hashlib, json, os, urllib.parse, urllib.request
from pathlib import Path
D = Path(__file__).resolve().parent
META = json.loads((D / "meta.json").read_text(encoding="utf-8"))["items"]
FILES = json.loads((D / "files.json").read_text(encoding="utf-8"))
RES = D / "result.json"
res = json.loads(RES.read_text(encoding="utf-8")) if RES.exists() else {}

def dl(fid):
    u = f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
    with polite.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=300) as r:
        return r.read()

def token():
    body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    with polite.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=body), timeout=60) as r:
        return json.load(r)["access_token"]

tok = token()
for it in META:
    k = it["key"]
    if k in res and res[k].get("id"):
        print("כבר עלה", k); continue
    f = FILES[k]
    data = b"".join(dl(p) for p in f["parts"])
    if hashlib.sha256(data).hexdigest() != f["sha256"]:
        res[k] = {"error": "הקובץ שהורד לא תואם"}; print("לא תואם", k); continue
    status = {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if it.get("publishAt"):
        status.update({"privacyStatus": "private", "publishAt": it["publishAt"]})
    meta = {"snippet": {"title": it["title"][:100], "description": it["desc"][:4900], "categoryId": "24",
                        "defaultLanguage": "he", "defaultAudioLanguage": "he", "tags": it["tags"]}, "status": status}
    req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta).encode(), method="POST",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))})
    try:
        with polite.urlopen(req, timeout=60) as r:
            loc = r.headers["Location"]
        with polite.urlopen(urllib.request.Request(loc, data=data, method="PUT", headers={"Content-Type": "video/mp4"}), timeout=900) as r:
            vid = json.loads(r.read()).get("id")
        res[k] = {"id": vid, "publishAt": it.get("publishAt")}
        print("עלה", k, vid)
        if f.get("thumb") and vid:
            try:
                img = dl(f["thumb"])
                with polite.urlopen(urllib.request.Request(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                        data=img, method="POST", headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}), timeout=120) as r:
                    res[k]["thumb"] = "ok"
            except Exception as e:
                res[k]["thumb"] = (e.read().decode()[:200] if hasattr(e, "read") else str(e)[:200])
    except Exception as e:
        res[k] = {"error": (e.read().decode()[:400] if hasattr(e, "read") else str(e)[:400])}
        print("שגיאה", k, res[k])
    RES.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
RES.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
