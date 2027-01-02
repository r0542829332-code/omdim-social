#!/usr/bin/env python3
"""פלייליסט ציבורי "פרשת השבוע" בערוץ של "החותם האנושי", וכל סרטון פרשה נכנס אליו (ביקש רם 2.1.2027).
משתמש בפלייליסט קיים באותו שם אם יש, ולא מוסיף סרטון פעמיים. רץ מ-parasha-yt.yml אחרי ההעלאה."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite
import json, os, urllib.parse, urllib.request
from pathlib import Path
D = Path(__file__).resolve().parent
RES = D / "yt_result.json"
res = json.loads(RES.read_text(encoding="utf-8")) if RES.exists() else {}
NAME = "פרשת השבוע"
body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                               "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
with polite.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=body), timeout=60) as r:
    tok = json.load(r)["access_token"]
H = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8"}
API = "https://www.googleapis.com/youtube/v3/"
def call(path, data=None, method=None):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode() if data is not None else None, headers=H, method=method)
    with polite.urlopen(req, timeout=60) as r:
        return json.load(r)
pl = res.get("_playlist")
if not pl:
    tok_ = ""
    while pl is None:
        d = call("playlists?part=snippet&mine=true&maxResults=50" + (f"&pageToken={tok_}" if tok_ else ""))
        for it in d.get("items", []):
            if it["snippet"]["title"].strip() == NAME: pl = it["id"]
        tok_ = d.get("nextPageToken")
        if not tok_: break
    if not pl:
        d = call("playlists?part=snippet,status", {"snippet": {"title": NAME, "defaultLanguage": "he",
                 "description": "פרשת השבוע בסרטון מצויר בעברית, בכל שבוע מחדש, עם חיבור לאירועי השבוע. בסגנון הסרט המצויר \"החותם האנושי\" מאת רם שמריהו מנשה. נוצר בעזרת בינה מלאכותית."},
                 "status": {"privacyStatus": "public"}}, "POST")
        pl = d["id"]; print("נוצר פלייליסט", pl)
    res["_playlist"] = pl
have = set()
tok_ = ""
while True:
    d = call(f"playlistItems?part=contentDetails&playlistId={pl}&maxResults=50" + (f"&pageToken={tok_}" if tok_ else ""))
    have |= {i["contentDetails"]["videoId"] for i in d.get("items", [])}
    tok_ = d.get("nextPageToken")
    if not tok_: break
for k, v in res.items():
    if k.startswith("_") or not isinstance(v, dict) or not v.get("id") or v["id"] in have: continue
    try:
        call("playlistItems?part=snippet", {"snippet": {"playlistId": pl, "resourceId": {"kind": "youtube#video", "videoId": v["id"]}}}, "POST")
        v["playlist"] = "ok"; print("נוסף לפלייליסט", k)
    except Exception as e:
        v["playlist"] = (e.read().decode()[:300] if hasattr(e, "read") else str(e)[:300])
RES.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
