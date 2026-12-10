#!/usr/bin/env python3
"""שיפור ערוץ היוטיוב (ביקש רם 6.12.2026):
1. מוסיף לסוף התיאור של כל סרטון הזמנה להירשם לערוץ + קישורים לאתר (עם סימון מעקב) ולספוטיפיי. לא נוגע בשאר התיאור.
2. מסדר את פרקי "עומדים על הרגליים" ברשימת השמעה משלהם.
מכסת יוטיוב: עד ~150 עדכונים ביום, ממשיך מאיפה שעצר (המצב נשמר ב-stats/yt_improve.json).
  python yt_improve.py check  - קריאה בלבד: הרשאה, מספר סרטונים ודוגמאות
  python yt_improve.py run    - מבצע
"""
import polite  # פניות מנומסות – ראו polite.py
import json, os, sys, urllib.parse, urllib.request, urllib.error
from pathlib import Path
import utm

ROOT = Path(__file__).parent
ST = ROOT / "stats" / "yt_improve.json"
CH = "UCp42msKfLL-Tm70Fm-X0PCQ"
MARK = "🔔 להרשמה לערוץ"
SITE = "https://r0542829332-code.github.io/omdim-social/"
SPOTIFY = "https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob"
PL_TITLE = "עומדים על הרגליים – ספר שמע לשיווי משקל (כל המפגשים)"
DAILY = int(os.environ.get("YT_DAILY", "40"))  # 40 פעולות × 50 יחידות = 2,000 מתוך 10,000 ביום, כדי להשאיר מקום להעלאות


def block(vid):
    return ("\n\n━━━━━━━━━━\n"
            f"{MARK}: https://www.youtube.com/channel/{CH}?sub_confirmation=1\n"
            f"🌐 כל הספרים, ההרצאות ומוצרי האלוורה: {utm.tag(SITE, 'youtube', 'description')}\n"
            f"🎧 ספרי השמע בספוטיפיי: {SPOTIFY}\n"
            f"💬 \"מסר השעה\" – אפליקציה חינמית: {utm.tag(SITE + 'meser/', 'youtube', 'description')}")


def req(url, data=None, method=None, tok=None):
    h = {"Content-Type": "application/json"}
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None, headers=h, method=method)
    try:
        with polite.urlopen(r, timeout=60) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode()[:300]}")


def token():
    body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ.get("YT_CLIENT_SECRET", ""),
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    with polite.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=body), timeout=60) as r:
        return json.loads(r.read())


API = "https://www.googleapis.com/youtube/v3/"


def uploads(tok):
    ch = req(API + "channels?part=contentDetails&mine=true", tok=tok)
    pl = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], ""
    while True:
        j = req(API + f"playlistItems?part=contentDetails&maxResults=50&playlistId={pl}&pageToken={page}", tok=tok)
        ids += [i["contentDetails"]["videoId"] for i in j.get("items", [])]
        page = j.get("nextPageToken")
        if not page:
            return ids


def videos(tok, ids):
    out = []
    for k in range(0, len(ids), 50):
        j = req(API + "videos?part=snippet,status&id=" + ",".join(ids[k:k + 50]), tok=tok)
        out += j.get("items", [])
    return out


def is_omdim(v):
    t = v["snippet"]["title"] + " " + v["snippet"].get("description", "")[:300]
    return "עומדים על הרגליים" in t or "עומדים על הרגלים" in t


def main(mode):
    t = token()
    tok = t["access_token"]
    info = json.loads(polite.urlopen("https://oauth2.googleapis.com/tokeninfo?access_token=" + tok, timeout=30).read())
    scopes = info.get("scope", "")
    print("הרשאות:", scopes)
    can_edit = any(s in scopes for s in ("auth/youtube ", "auth/youtube.force-ssl")) or scopes.endswith("auth/youtube")
    if not can_edit:  # ההרשאה הנוכחית מאפשרת רק העלאה – גם קריאת רשימת הסרטונים דורשת הרשאה רחבה יותר (9.12.2026)
        print("⏸️ ממתין לחיבור מחדש של יוטיוב עם הרשאת עריכה (youtube.force-ssl) - רם צריך לאשר פעם אחת. מדלג בינתיים.")
        return
    ids = uploads(tok)
    vs = videos(tok, ids)
    todo = [v for v in vs if MARK not in v["snippet"].get("description", "")]
    om = [v for v in vs if is_omdim(v)]
    print(f"סרטונים: {len(vs)} | בלי הזמנה להירשם: {len(todo)} | פרקי עומדים על הרגליים: {len(om)} | אפשר לערוך: {can_edit}")
    for v in vs[:8]:
        print(" -", v["snippet"]["title"][:80], "|", v["status"]["privacyStatus"])
    if mode != "run":
        return
    if not can_edit:
        print("⏸️ ממתין לחיבור מחדש של יוטיוב עם הרשאת עריכה (youtube.force-ssl) - רם צריך לאשר פעם אחת. מדלג בינתיים.")
        return
    st = json.loads(ST.read_text(encoding="utf-8")) if ST.exists() else {}
    budget = DAILY
    # רשימת השמעה לפרקי הספר
    pl = st.get("playlist")
    if not pl and om:
        pl = req(API + "playlists?part=snippet,status", {"snippet": {"title": PL_TITLE, "description":
             "כל המפגשים של ספר השמע \"עומדים על הרגליים\" – תרגול עדין לשיווי משקל, בהשראת צ'יקונג וטאי צ'י. התרגול אינו מחליף ייעוץ רפואי."},
             "status": {"privacyStatus": "public"}}, tok=tok)["id"]
        st["playlist"] = pl; budget -= 1
    added = set(st.get("in_playlist", []))
    om_sorted = sorted(om, key=lambda v: v["snippet"].get("publishedAt", ""))
    for v in om_sorted:
        if budget <= 0:
            break
        if v["id"] in added or v["status"]["privacyStatus"] != "public":
            continue
        try:
            req(API + "playlistItems?part=snippet", {"snippet": {"playlistId": pl, "resourceId": {"kind": "youtube#video", "videoId": v["id"]}}}, tok=tok)
            added.add(v["id"]); budget -= 1
        except RuntimeError as e:
            print("רשימה נכשל:", v["id"], str(e)[:150])
            if "quota" in str(e).lower():
                budget = 0
    st["in_playlist"] = sorted(added)
    done = 0
    for v in todo:
        if budget <= 0:
            break
        sn = v["snippet"]
        body = {"id": v["id"], "snippet": {"title": sn["title"], "categoryId": sn.get("categoryId", "22"),
                                           "description": (sn.get("description", "").rstrip() + block(v["id"]))[:4900],
                                           "tags": sn.get("tags", []), "defaultLanguage": sn.get("defaultLanguage", "iw")}}
        if not sn.get("defaultLanguage"):
            body["snippet"].pop("defaultLanguage")
        try:
            req(API + "videos?part=snippet", body, method="PUT", tok=tok); done += 1; budget -= 1
        except RuntimeError as e:
            print("עדכון נכשל:", v["id"], str(e)[:150])
            if "quota" in str(e).lower():
                break
    st["descriptions_left"] = len(todo) - done
    ST.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"עודכנו היום {done} תיאורים, נשארו {len(todo) - done}. ברשימת ההשמעה: {len(added)} פרקים.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "check")
