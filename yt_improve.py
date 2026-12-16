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
import seo

ROOT = Path(__file__).parent
ST = ROOT / "stats" / "yt_improve.json"
CH = "UCp42msKfLL-Tm70Fm-X0PCQ"
MARK = "🔔 להרשמה לערוץ"
SITE = "https://r0542829332-code.github.io/omdim-social/"
SPOTIFY = "https://open.spotify.com/show/5YQGBl2fxs1BerDIxUNZob"
PL_TITLE = "עומדים על הרגליים – ספר שמע לשיווי משקל (כל המפגשים)"
DAILY = int(os.environ.get("YT_DAILY", "40"))
COMMENTS_DAILY = int(os.environ.get("YT_COMMENTS_DAILY", "6"))  # תגובות עם קישור: מעט ביום, בניסוחים שונים, כדי לא להיראות כספאם  # 40 פעולות × 50 יחידות = 2,000 מתוך 10,000 ביום, כדי להשאיר מקום להעלאות


GIFT_TOP = "🎁 מתנה חינם – 7 תרגילי בוקר לשיווי משקל (PDF): "  # שורה ראשונה בתיאור (ביקש רם 16.12.2026)


def gift_top():
    return GIFT_TOP + utm.tag(SITE + "subscribe/", "youtube", "gift_top") + "\n\n"


def block(vid):
    return ("\n\n━━━━━━━━━━\n"
            f"{MARK}: https://www.youtube.com/channel/{CH}?sub_confirmation=1\n"
            f"🌐 כל הספרים, ההרצאות ומוצרי האלוורה: {utm.tag(SITE, 'youtube', 'description')}\n"
            f"🎧 ספרי השמע בספוטיפיי: {SPOTIFY}\n"
            f"🌱 אתגר 21 יום בטלגרם – תרגיל קצר כל יום, בחינם: {utm.tag(SITE + 'challenge/', 'youtube', 'description')}\n"
            f"📸 תרגיל קצר כל יום באינסטגרם: https://www.instagram.com/r0542829332/\n"
            f"💬 \"מסר השעה\" – אפליקציה חינמית: {utm.tag(SITE + 'meser/', 'youtube', 'description')}")


def new_desc(d):
    """מתנה בשורה הראשונה + בלוק הקישורים בסוף. פעם אחת לכל סרטון, בעדכון אחד."""
    d = d.strip()
    if GIFT_TOP not in d:
        d = gift_top() + d
    if MARK not in d:
        d = d.rstrip() + block(None)
    return d[:4900]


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


COMMENT_TEXTS = (
    "📚 הספר המלא \"{book}\" זמין בחנות: {store}\n🎁 פרקים לדוגמה במתנה: {gift}",
    "אהבתם את הקטע? את כל הספר \"{book}\" אפשר להשיג כאן: {store}\nופרקים לדוגמה בחינם: {gift}",
    "🎧 רוצים להמשיך? הספר \"{book}\" – {store}\nמתנה למצטרפים (פרקים לדוגמה): {gift}",
)
BOOKS = {  # ספר: (קישור לחנות, דף המתנה)
    "עומדים על הרגליים": ("https://www.bookpod.co.il/index.php/component/virtuemart/manufacturer/1279?Itemid=0", SITE + "subscribe/"),
    "זכות, לא בושה": ("https://www.bookpod.co.il/index.php/component/virtuemart/manufacturer/1279?Itemid=0", SITE + "subscribe/"),
    "רפואה בבית האדם": ("https://bookpod.co.il/book/%D7%A8%D7%A4%D7%95%D7%90%D7%94-%D7%91%D7%91%D7%99%D7%AA-%D7%94%D7%90%D7%93%D7%9D-34565", SITE + "refua/"),
}


def book_info(text):
    for b, (store, gift) in BOOKS.items():
        if b in text:
            return b, store, gift
    for p in (ROOT / "books").glob("*/book.json"):
        bj = json.loads(p.read_text(encoding="utf-8"))
        if bj["title"] in text:
            return bj["title"], bj.get("url") or BOOKS["עומדים על הרגליים"][0], SITE + p.parent.name + "/"
    return None


def improve_titles(tok, vs, st, budget):
    """מוסיף ביטוי חיפוש לכותרות קיימות (פעם אחת לכל סרטון)."""
    done_ids = set(st.get("seo_titled", []))
    n = 0
    for v in vs:
        if budget <= 0:
            break
        sn = v["snippet"]
        if v["id"] in done_ids or v["status"]["privacyStatus"] != "public":
            continue
        topic = seo.topic_for(sn["title"])
        if not topic or topic in sn["title"]:
            done_ids.add(v["id"]); continue
        parts = [p.strip() for p in sn["title"].replace("#Shorts", "").split("|")]
        shorts = "#Shorts" in sn["title"]
        full = "ספר שמע מלא" in sn["title"]
        head = parts[0]
        book = next((b for b, _ in seo.TOPICS if b in sn["title"]), parts[-1].replace(" – ספר שמע מלא", ""))
        new = seo.seo_title(head, book, shorts=shorts, full=full)
        body = {"id": v["id"], "snippet": {"title": new, "categoryId": sn.get("categoryId", "22"),
                                           "description": sn.get("description", ""), "tags": sn.get("tags", [])}}
        if sn.get("defaultLanguage"):
            body["snippet"]["defaultLanguage"] = sn["defaultLanguage"]
        try:
            req(API + "videos?part=snippet", body, method="PUT", tok=tok)
            done_ids.add(v["id"]); n += 1; budget -= 1
        except RuntimeError as e:
            print("כותרת נכשלה:", v["id"], str(e)[:150])
            if "quota" in str(e).lower():
                break
    st["seo_titled"] = sorted(done_ids)
    print(f"כותרות שעודכנו היום: {n}")
    return budget


def add_comments(tok, vs, st):
    """תגובה אחת של הערוץ עם קישור לספר ולמתנה, מתחת לסרטונים הנצפים קודם. נעיצה אפשרית רק ידנית ביוטיוב סטודיו."""
    done_ids = set(st.get("commented", []))
    n = 0
    for v in vs:
        if n >= COMMENTS_DAILY:
            break
        if v["id"] in done_ids or v["status"]["privacyStatus"] != "public":
            continue
        info = book_info(v["snippet"]["title"] + " " + v["snippet"].get("description", "")[:200])
        if not info:
            done_ids.add(v["id"]); continue
        book, store, gift = info
        text = COMMENT_TEXTS[len(done_ids) % len(COMMENT_TEXTS)].format(
            book=book, store=store, gift=utm.tag(gift, "youtube", "comment"))
        try:
            req(API + "commentThreads?part=snippet", {"snippet": {"videoId": v["id"], "topLevelComment": {"snippet": {"textOriginal": text}}}}, tok=tok)
            done_ids.add(v["id"]); n += 1
        except RuntimeError as e:
            print("תגובה נכשלה:", v["id"], str(e)[:150])
            if "quota" in str(e).lower() or "forbidden" in str(e).lower():
                break
    st["commented"] = sorted(done_ids)
    print(f"תגובות עם קישור היום: {n}")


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
    todo = [v for v in vs if MARK not in v["snippet"].get("description", "") or GIFT_TOP not in v["snippet"].get("description", "")]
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
    pl_floor = budget - 15  # עד 15 הוספות לרשימת ההשמעה ביום, כדי שיישאר תקציב לתיאורים ולכותרות (12.12.2026)
    for v in om_sorted:
        if budget <= max(pl_floor + 8, 0):  # עד 7 לרשימת עומדים, השאר לרשימות של שאר הספרים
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
    # רשימת השמעה לכל ספר נוסף (ביקש רם 12.12.2026): סרטוני הקטעים המלאים, לפי סדר הפרסום, באותו תקציב יומי
    import books_info
    pls = st.setdefault("playlists", {})
    inpl = st.setdefault("in_playlists", {})
    for slug in ("chotam", "refua", "zchut", "nega", "mila", "pensia"):
        if budget <= max(pl_floor, 0):
            break
        bk = books_info.get(slug)
        mine = [v for v in vs if v["snippet"]["title"].startswith(bk["name"]) or f"| {bk['name']}" in v["snippet"]["title"]]
        full = [v for v in mine if "#Shorts" not in v["snippet"]["title"]] or mine
        full = [v for v in sorted(full, key=lambda v: v["snippet"].get("publishedAt", "")) if v["status"]["privacyStatus"] == "public"]
        if not full:
            continue
        if slug not in pls:
            try:
                pls[slug] = req(API + "playlists?part=snippet,status", {"snippet": {"title": f"{bk['name']} – ספר שמע מלא לפי הסדר",
                                "description": f"כל הקטעים של ספר השמע \"{bk['name']}\" מאת רם שמריהו מנשה, לפי הסדר. {bk['about']} הספר המודפס: {bk['store']}"},
                                "status": {"privacyStatus": "public"}}, tok=tok)["id"]
                budget -= 1
            except RuntimeError as e:
                print("יצירת רשימה נכשלה:", slug, str(e)[:150]); break
        have = set(inpl.get(slug, []))
        for v in full:
            if budget <= max(pl_floor, 0):
                break
            if v["id"] in have:
                continue
            try:
                req(API + "playlistItems?part=snippet", {"snippet": {"playlistId": pls[slug], "resourceId": {"kind": "youtube#video", "videoId": v["id"]}}}, tok=tok)
                have.add(v["id"]); budget -= 1
            except RuntimeError as e:
                print("רשימה נכשל:", slug, v["id"], str(e)[:150])
                if "quota" in str(e).lower():
                    budget = 0
        inpl[slug] = sorted(have)
    print("רשימות לפי ספר:", {k: len(v) for k, v in inpl.items()})
    try:  # הנצפים קודם – שם המתנה תיראה הכי הרבה (16.12.2026)
        vstat = {}
        for k in range(0, len(vs), 50):
            j = req(API + "videos?part=statistics&id=" + ",".join(x["id"] for x in vs[k:k + 50]), tok=tok)
            vstat.update({i["id"]: int(i["statistics"].get("viewCount", 0)) for i in j.get("items", [])})
        todo = sorted(todo, key=lambda x: -vstat.get(x["id"], 0))
    except RuntimeError as e:
        print("מיון לפי צפיות נכשל:", str(e)[:120])
    done = 0
    title_share = min(4, budget // 3)  # עד 10 עדכוני כותרת ביום עם ביטויי חיפוש (12.12.2026)
    for v in todo:
        if budget <= title_share:
            break
        sn = v["snippet"]
        body = {"id": v["id"], "snippet": {"title": sn["title"], "categoryId": sn.get("categoryId", "22"),
                                           "description": new_desc(sn.get("description", "")),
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
    # סדר לפי צפיות: הנצפים קודם
    try:
        stats = {}
        for k in range(0, len(vs), 50):
            j = req(API + "videos?part=statistics&id=" + ",".join(x["id"] for x in vs[k:k + 50]), tok=tok)
            stats.update({i["id"]: int(i["statistics"].get("viewCount", 0)) for i in j.get("items", [])})
        vs = sorted(vs, key=lambda x: -stats.get(x["id"], 0))
    except RuntimeError as e:
        print("מיון לפי צפיות נכשל:", str(e)[:120])
    budget = improve_titles(tok, vs, st, budget)
    add_comments(tok, vs, st)
    ST.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"עודכנו היום {done} תיאורים, נשארו {len(todo) - done}. ברשימת ההשמעה: {len(added)} פרקים.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "check")
