#!/usr/bin/env python3
"""מעלה ליוטיוב את סרטון פרשת השבוע (אישר רם 2.1.2027 "להעלות עכשיו"). רץ מ-parasha-yt.yml.
הקובץ מגיע מענף parasha-video-drafts. לא מעלה פעמיים: מה שכבר ב-yt_result.json מדלגים. מסומן כתוכן סינתטי."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite
import hashlib, json, os, urllib.parse, urllib.request
from pathlib import Path
D = Path(__file__).resolve().parent
M = json.loads((D / "yt_meta.json").read_text(encoding="utf-8"))
SRC = Path(os.environ.get("SRC", "/tmp/pv"))
RES = D / "yt_result.json"
res = json.loads(RES.read_text(encoding="utf-8")) if RES.exists() else {}
k = M["key"]
if res.get(k, {}).get("id"):
    print("כבר עלה", res[k]["id"]); sys_exit = True
else:
    data = (SRC / "vaera_pilot.mp4").read_bytes()
    want = (SRC / "vaera_pilot.sha256").read_text().strip()
    if hashlib.sha256(data).hexdigest() != want:
        res[k] = {"error": "הקובץ לא תואם"}
    else:
        body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                       "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
        with polite.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=body), timeout=60) as r:
            tok = json.load(r)["access_token"]
        meta = {"snippet": {"title": M["title"][:100], "description": M["desc"][:4900], "categoryId": M.get("category", "27"),
                            "defaultLanguage": "he", "defaultAudioLanguage": "he", "tags": M["tags"]},
                "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
        try:
            req = urllib.request.Request("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                data=json.dumps(meta).encode(), method="POST",
                headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                         "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))})
            with polite.urlopen(req, timeout=60) as r:
                loc = r.headers["Location"]
            with polite.urlopen(urllib.request.Request(loc, data=data, method="PUT", headers={"Content-Type": "video/mp4"}), timeout=900) as r:
                vid = json.loads(r.read()).get("id")
            res[k] = {"id": vid}
            print("עלה", vid)
            try:
                img = (SRC / "thumb.jpg").read_bytes()
                with polite.urlopen(urllib.request.Request(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                        data=img, method="POST", headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}), timeout=120):
                    res[k]["thumb"] = "ok"
            except Exception as e:
                res[k]["thumb"] = (e.read().decode()[:200] if hasattr(e, "read") else str(e)[:200])
        except Exception as e:
            res[k] = {"error": (e.read().decode()[:400] if hasattr(e, "read") else str(e)[:400])}
            print("שגיאה", res[k])
RES.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
