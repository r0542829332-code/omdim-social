#!/usr/bin/env python3
"""
מוסיף לפלייליסט "עומדים על הרגליים" בספוטיפיי כל פרק חדש מהספר שכבר הופיע בספוטיפיי.

ספוטיפיי קורא את הפיד החדש בעצמו, ולפעמים זה לוקח כמה שעות. לכן הסקריפט רץ בכל ריצה יומית,
ומוסיף רק פרקים שכבר מופיעים בתוכנית ועוד לא נמצאים בפלייליסט. פרק שעוד לא הופיע ייכנס בריצה הבאה.

דרוש (Secrets): SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REFRESH_TOKEN
(טוקן עם ההרשאות playlist-modify-public ו-playlist-modify-private).
"""
import polite  # פניות מנומסות – ראו polite.py
import base64
import json
import re
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHOW_ID = os.environ.get("SPOTIFY_SHOW_ID", "5YQGBl2fxs1BerDIxUNZob")
PLAYLIST_ID = os.environ.get("SPOTIFY_PLAYLIST_ID", "5VSE3M9XYJgpyexes8HXko")
CID = os.environ.get("SPOTIFY_CLIENT_ID", "").strip()
SECRET = os.environ.get("SPOTIFY_CLIENT_SECRET", "").strip()
REFRESH = os.environ.get("SPOTIFY_REFRESH_TOKEN", "").strip()
API = "https://api.spotify.com/v1"


def req(url, data=None, method=None, token=None, headers=None):
    h = dict(headers or {})
    if token:
        h["Authorization"] = f"Bearer {token}"
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with polite.urlopen(r, timeout=60) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Spotify {e.code}: {e.read().decode()[:400]}")


def token():
    auth = base64.b64encode(f"{CID}:{SECRET}".encode()).decode()
    body = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": REFRESH}).encode()
    return req("https://accounts.spotify.com/api/token", data=body,
               headers={"Authorization": f"Basic {auth}",
                        "Content-Type": "application/x-www-form-urlencoded"})["access_token"]


def paged(url, tok):
    while url:
        page = req(url, token=tok)
        yield from page.get("items", [])
        url = page.get("next")


def main():
    if not (CID and SECRET and REFRESH):
        print("אין פרטי Spotify API - מדלג על הפלייליסט")
        return
    db = json.loads((ROOT / "episodes.json").read_text(encoding="utf-8"))
    norm = lambda t: re.sub(r"^עומדים על הרגליים\s*[–-]\s*", "", t.strip())  # עם או בלי שם הספר
    wanted = [norm(i["title"]) for i in db["items"] if i.get("section")]  # רק פרקים שנוספו דרך GitHub
    if not wanted:
        print("אין פרקים חדשים לפלייליסט")
        return
    tok = token()
    show = {}
    for ep in paged(f"{API}/shows/{SHOW_ID}/episodes?market=IL&limit=50", tok):
        if ep:
            show[norm(ep["name"])] = ep["uri"]
    in_pl = set()
    for it in paged(f"{API}/playlists/{PLAYLIST_ID}/tracks?limit=100&fields=items(track(uri)),next", tok):
        if it.get("track"):
            in_pl.add(it["track"]["uri"])
    add, waiting = [], []
    for t in wanted:  # לפי הסדר בפיד, מהישן לחדש
        uri = show.get(t)
        if not uri:
            waiting.append(t)
        elif uri not in in_pl:
            add.append(uri)
    if add:
        req(f"{API}/playlists/{PLAYLIST_ID}/tracks", data=json.dumps({"uris": add}).encode(),
            method="POST", token=tok, headers={"Content-Type": "application/json"})
    print(f"נוספו לפלייליסט: {len(add)}. עוד לא הופיעו בספוטיפיי: {len(waiting)}")
    for t in waiting:
        print("  ממתין:", t)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # תקלה בפלייליסט לא עוצרת את הפרסום בפייסבוק
        print("שגיאת פלייליסט:", e)
        sys.exit(1)
