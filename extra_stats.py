"""תוספות ללוח המחוונים (ביקש רם 7.12.2026): יוטיוב לעומק, הפוסט המצליח של השבוע, מבקרים באתר כגרף,
לחיצות על קישורי קנייה, צפיות בערוץ הטלגרם והורדות הפודקאסט (OP3).
רץ מתוך report.py כל בוקר. כל חלק עטוף בניסיון משלו – חלק שנכשל לא עוצר את השאר.
מחזיר (numbers, highlights): מספרים להיום, ורשימות קצרות להצגה בלוח.
פניות מעטות ומרווחות (polite), פעם ביום, לפי תנאי השימוש של כל שירות.
"""
import polite  # פניות מנומסות – ראו polite.py
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

GRAPH = "https://graph.facebook.com/v21.0"
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
YT_CID = os.environ.get("YT_CLIENT_ID", "").strip()
YT_SECRET = os.environ.get("YT_CLIENT_SECRET", "").strip()
YT_REFRESH = os.environ.get("YT_REFRESH_TOKEN", "").strip()
YT_API_KEY = os.environ.get("YT_API_KEY", "").strip()
YT_CHANNEL = "UCp42msKfLL-Tm70Fm-X0PCQ"
OP3_TOKEN = os.environ.get("OP3_TOKEN", "").strip()
OP3_SHOW = os.environ.get("OP3_SHOW_UUID", "").strip()
FEED_URL = "https://r0542829332-code.github.io/omdim-social/feed.xml"
TG_CHANNEL = "omdim_al_haraglayim"


def _get(url, params=None, headers=None, data=None, raw=False):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    r = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0", **(headers or {})})
    try:
        with polite.urlopen(r, timeout=60) as resp:
            b = resp.read()
            return b.decode("utf-8", "ignore") if raw else json.loads(b or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode()[:160]}")


def _short(t, n=70):
    t = re.sub(r"\s+", " ", (t or "")).strip()
    return t[:n] + ("…" if len(t) > n else "") if t else "(בלי טקסט)"


# ---------- פייסבוק ואינסטגרם: הפוסט המצליח של השבוע ----------
def top_posts():
    """כל רשת בנפרד – אם אחת נכשלת, השנייה עדיין נבדקת. פייסבוק דרך נתוני התובנות (הרשאה שכבר קיימת)."""
    out = []
    since = int(dt.datetime.now(dt.timezone.utc).timestamp()) - 7 * 86400
    if FB_TOKEN and FB_PAGE_ID:
        try:
            d = _get(f"{GRAPH}/{FB_PAGE_ID}/published_posts", {
                "fields": "message,permalink_url,insights.metric(post_reactions_by_type_total,post_clicks)",
                "since": since, "limit": 50, "access_token": FB_TOKEN})
            best = None
            for p in d.get("data", []):
                score = 0
                for m in (p.get("insights") or {}).get("data", []):
                    v = (m.get("values") or [{}])[0].get("value", 0)
                    score += sum(v.values()) if isinstance(v, dict) else (v or 0)
                if best is None or score > best[0]:
                    best = (score, p)
            if best:
                p = best[1]
                out.append({"net": "פייסבוק", "text": _short(p.get("message")), "url": p.get("permalink_url", ""),
                            "score": best[0], "label": "תגובות ולחיצות"})
        except Exception as e:
            print("top_posts פייסבוק:", str(e)[:150])
    if FB_TOKEN and IG_USER_ID:
        try:
            d = _get(f"{GRAPH}/{IG_USER_ID}/media", {"fields": "caption,permalink,like_count,comments_count,timestamp",
                                                       "limit": 50, "access_token": FB_TOKEN})
            best = None
            for p in d.get("data", []):
                try:
                    t = dt.datetime.fromisoformat(p["timestamp"].replace("+0000", "+00:00")).timestamp()
                except Exception:
                    continue
                if t < since:
                    continue
                score = p.get("like_count", 0) + p.get("comments_count", 0)
                if best is None or score > best[0]:
                    best = (score, p)
            if best:
                p = best[1]
                out.append({"net": "אינסטגרם", "text": _short(p.get("caption")), "url": p.get("permalink", ""),
                            "score": best[0], "label": "לייקים ותגובות"})
        except Exception as e:
            print("top_posts אינסטגרם:", str(e)[:150])
    return out


# ---------- יוטיוב ----------
def _yt_token():
    body = urllib.parse.urlencode({"client_id": YT_CID, "client_secret": YT_SECRET,
                                   "refresh_token": YT_REFRESH, "grant_type": "refresh_token"}).encode()
    return _get("https://oauth2.googleapis.com/token", data=body)["access_token"]


def youtube():
    """שעות צפייה ב-7 ימים והסרטונים המובילים (YouTube Analytics). אם אין הרשאה – הסרטונים האחרונים לפי צפיות."""
    nums, tops = {}, []
    end = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    start = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    titles = {}
    if YT_CID and YT_REFRESH:
        try:
            h = {"Authorization": f"Bearer {_yt_token()}"}
            base = "https://youtubeanalytics.googleapis.com/v2/reports"
            r = _get(base, {"ids": "channel==MINE", "startDate": start, "endDate": end,
                            "metrics": "views,estimatedMinutesWatched,subscribersGained"}, headers=h)
            if r.get("rows"):
                v, m, s = r["rows"][0]
                nums["yt_views_7d"] = v
                nums["yt_watch_hours_7d"] = round(m / 60, 1)
                nums["yt_subs_gained_7d"] = s
            r = _get(base, {"ids": "channel==MINE", "startDate": start, "endDate": end, "dimensions": "video",
                            "metrics": "views,subscribersGained", "sort": "-views", "maxResults": 5}, headers=h)
            ids = [row[0] for row in r.get("rows", [])]
            if ids:
                v = _get("https://www.googleapis.com/youtube/v3/videos", {"part": "snippet", "id": ",".join(ids)}, headers=h)
                titles = {i["id"]: i["snippet"]["title"] for i in v.get("items", [])}
                for row in r["rows"]:
                    tops.append({"title": _short(titles.get(row[0], row[0]), 60), "url": f"https://youtu.be/{row[0]}",
                                 "views": row[1], "subs": row[2]})
            return nums, tops
        except Exception as e:
            print("YouTube Analytics:", str(e)[:150])
    # גיבוי: נתונים ציבוריים של 50 הסרטונים האחרונים
    if YT_API_KEY:
        up = "UU" + YT_CHANNEL[2:]
        pl = _get("https://www.googleapis.com/youtube/v3/playlistItems",
                  {"part": "contentDetails", "playlistId": up, "maxResults": 50, "key": YT_API_KEY})
        ids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
        if ids:
            v = _get("https://www.googleapis.com/youtube/v3/videos",
                     {"part": "snippet,statistics", "id": ",".join(ids), "key": YT_API_KEY})
            items = sorted(v.get("items", []), key=lambda i: -int(i["statistics"].get("viewCount", 0)))[:5]
            tops = [{"title": _short(i["snippet"]["title"], 60), "url": f"https://youtu.be/{i['id']}",
                     "views": int(i["statistics"].get("viewCount", 0)), "subs": None} for i in items]
    return nums, tops


# ---------- אתר ובלוגים (Google Analytics) ----------
CLICK_EVENTS = {"forever_click": "forever_clicks_7d", "bookpod_click": "bookpod_clicks_7d", "buy_click": "bookpod_clicks_7d",
                "newsletter_signup": "signups_7d", "gift_download": "gift_downloads_7d",
                "whatsapp_share": "wa_shares_7d", "feedback_click": "feedback_clicks_7d"}
# דפי האתר לפי שם (ביקש רם 10.12.2026: אנליטיקה לכל הדפים החדשים)
PAGES = (("/refua/", "רפואה בבית האדם"), ("/nega/", "נגע בעור"), ("/mila/", "מילה שבונה"), ("/pensia/", "היום שבו כולם יצאו לפנסיה"),
         ("/subscribe/", "הרשמה לניוזלטר"), ("/meser/", "מסר השעה"), ("/zchut/", "זכות, לא בושה"), ("/hamelech/", "המלך"),
         ("/articles/", "כתבות"), ("/episodes/", "עמודי פרקים"), ("/challenge/", "אתגר 21 יום"), ("/dr-savta/", "ד\"ר סבתא"),
         ("/books/", "הספרים"), ("/book-production/", "הפקת ספרים"))
NAMES = {"facebook": "פייסבוק", "m.facebook.com": "פייסבוק", "l.facebook.com": "פייסבוק", "lm.facebook.com": "פייסבוק",
         "instagram": "אינסטגרם", "l.instagram.com": "אינסטגרם", "telegram": "טלגרם", "t.me": "טלגרם",
         "web.telegram.org": "טלגרם", "threads": "ת'רדס", "youtube": "יוטיוב", "youtube.com": "יוטיוב",
         "pinterest": "פינטרסט", "pinterest.com": "פינטרסט", "bluesky": "בלוסקיי", "bsky.app": "בלוסקיי",
         "go.bsky.app": "בלוסקיי", "google": "חיפוש בגוגל", "(direct)": "ישיר", "newsletter": "ניוזלטר",
         "omdim-al-haraglayim.blogspot.com": "הבלוג", "salshikum.blogspot.com": "בלוג סל שיקום"}


def analytics():
    key, prop = os.environ.get("GA_SA_KEY"), (os.environ.get("GA_PROPERTY_ID") or "567148500").strip()
    if not key:
        return {}, {}
    from google.oauth2 import service_account
    from google.auth.transport.requests import AuthorizedSession
    cred = service_account.Credentials.from_service_account_info(
        json.loads(key), scopes=["https://www.googleapis.com/auth/analytics.readonly"])
    s = AuthorizedSession(cred)
    url = f"https://analyticsdata.googleapis.com/v1beta/properties/{prop}:runReport"

    def run(body):
        r = s.post(url, json=body, timeout=60)
        r.raise_for_status()
        return r.json().get("rows", [])

    nums, hl = {}, {}
    # מבקרים לכל יום ב-30 הימים האחרונים (לגרף)
    rows = run({"dateRanges": [{"startDate": "30daysAgo", "endDate": "yesterday"}], "dimensions": [{"name": "date"}],
                "metrics": [{"name": "activeUsers"}], "orderBys": [{"dimension": {"dimensionName": "date"}}]})
    daily = [[f"{r['dimensionValues'][0]['value'][:4]}-{r['dimensionValues'][0]['value'][4:6]}-{r['dimensionValues'][0]['value'][6:]}",
              int(r["metricValues"][0]["value"])] for r in rows]
    hl["visitors_daily"] = daily
    nums["site_visitors_7d"] = sum(v for _, v in daily[-7:])
    # מבקרים ייחודיים ב-28 הימים האחרונים ובשלפניהם – לסקירת הנכסים (ביקש רם 1.1.2027)
    for key, rng in (("site_visitors_28d", ("28daysAgo", "yesterday")), ("site_visitors_prev28", ("56daysAgo", "29daysAgo"))):
        try:
            r = run({"dateRanges": [{"startDate": rng[0], "endDate": rng[1]}], "metrics": [{"name": "activeUsers"}]})
            nums[key] = int(r[0]["metricValues"][0]["value"]) if r else 0
        except Exception as ex:
            print("מבקרים 28 יום:", str(ex)[:120])
    # מאיפה הגיעו (7 ימים)
    rows = run({"dateRanges": [{"startDate": "7daysAgo", "endDate": "yesterday"}], "dimensions": [{"name": "sessionSource"}],
                "metrics": [{"name": "activeUsers"}], "limit": 50})
    agg = {}
    for r in rows:
        src = r["dimensionValues"][0]["value"].lower()
        n = NAMES.get(src, src)
        agg[n] = agg.get(n, 0) + int(r["metricValues"][0]["value"])
    hl["sources_7d"] = sorted(agg.items(), key=lambda x: -x[1])[:8]
    # לחיצות על קישורי קנייה (7 ימים)
    rows = run({"dateRanges": [{"startDate": "7daysAgo", "endDate": "yesterday"}],
                "dimensions": [{"name": "eventName"}], "metrics": [{"name": "eventCount"}],
                "dimensionFilter": {"filter": {"fieldName": "eventName", "inListFilter": {"values": list(CLICK_EVENTS)}}}})
    for k in set(CLICK_EVENTS.values()):
        nums[k] = 0
    for r in rows:
        nums[CLICK_EVENTS[r["dimensionValues"][0]["value"]]] += int(r["metricValues"][0]["value"])
    # כל דף באתר: מבקרים, הרשמות, הורדות מתנה ולחיצות לבוקפוד (7 ימים)
    try:
        def by_page(metrics, events=None):
            body = {"dateRanges": [{"startDate": "7daysAgo", "endDate": "yesterday"}], "dimensions": [{"name": "pagePath"}],
                    "metrics": [{"name": m} for m in metrics], "limit": 500}
            if events:
                body["dimensions"].append({"name": "eventName"})
                body["dimensionFilter"] = {"filter": {"fieldName": "eventName", "inListFilter": {"values": events}}}
            return run(body)
        pages = {path: {"name": name, "visitors": 0, "views": 0, "signups": 0, "gifts": 0, "bookpod": 0} for path, name in PAGES}
        pages["/"] = {"name": "דף הבית", "visitors": 0, "views": 0, "signups": 0, "gifts": 0, "bookpod": 0}

        def find(path):
            p = "/" + path.split("/omdim-social", 1)[-1].lstrip("/")
            for key, _ in PAGES:
                if p.startswith(key):
                    return key
            return "/" if p in ("/", "/index.html") else None
        for r in by_page(["activeUsers", "screenPageViews"]):
            k = find(r["dimensionValues"][0]["value"])
            if k:
                pages[k]["visitors"] += int(r["metricValues"][0]["value"])
                pages[k]["views"] += int(r["metricValues"][1]["value"])
        ev_key = {"newsletter_signup": "signups", "gift_download": "gifts", "bookpod_click": "bookpod", "buy_click": "bookpod"}
        for r in by_page(["eventCount"], list(ev_key)):
            k = find(r["dimensionValues"][0]["value"])
            if k:
                pages[k][ev_key[r["dimensionValues"][1]["value"]]] += int(r["metricValues"][0]["value"])
        hl["pages_7d"] = sorted([{"path": k, **v} for k, v in pages.items()], key=lambda x: -x["visitors"])
    except Exception as ex:
        print("דפי האתר:", str(ex)[:200])
    return nums, hl


# ---------- טלגרם: צפיות בפוסטים (תצוגה ציבורית של הערוץ) ----------
def _views(s):
    s = s.strip().upper().replace(",", "")
    m = re.match(r"([\d.]+)([KM]?)", s)
    if not m:
        return 0
    return int(float(m.group(1)) * {"": 1, "K": 1000, "M": 1_000_000}[m.group(2)])


def telegram_views():
    html = _get(f"https://t.me/s/{TG_CHANNEL}", raw=True)
    views = [_views(v) for v in re.findall(r'tgme_widget_message_views">([^<]+)<', html)]
    if not views:
        return {}
    last = views[-10:]
    return {"tg_avg_views": round(sum(last) / len(last), 1)}


# ---------- הורדות הפודקאסט (OP3) ----------
def op3():
    if not OP3_TOKEN:
        return {}
    h = {"Authorization": f"Bearer {OP3_TOKEN}"}
    show = OP3_SHOW
    if not show:  # לפי כתובת הפיד (base64url), כי בפיד אין podcast:guid
        import base64
        b64 = base64.urlsafe_b64encode(FEED_URL.encode()).decode().rstrip("=")
        show = _get(f"https://op3.dev/api/1/shows/{b64}", headers=h).get("showUuid", "")
    if not show:
        return {}
    d = _get("https://op3.dev/api/1/queries/show-download-counts", {"showUuid": show}, headers=h)
    c = (d.get("showDownloadCounts") or {}).get(show, {})
    out = {}
    if "monthlyDownloads" in c:
        out["podcast_downloads_30d"] = c["monthlyDownloads"]
    if c.get("weeklyDownloads"):
        out["podcast_downloads_7d"] = c["weeklyDownloads"][-1]
    return out


def collect():
    nums, hl = {}, {}
    for name, fn in (("top_posts", top_posts), ("youtube", youtube), ("analytics", analytics),
                     ("telegram", telegram_views), ("op3", op3)):
        try:
            r = fn()
        except Exception as e:
            print(f"{name}:", str(e)[:150])
            continue
        if name == "top_posts":
            hl["top_posts"] = r
        elif name == "youtube":
            nums.update(r[0])
            hl["top_videos"] = r[1]
        elif name == "analytics":
            nums.update(r[0])
            hl.update(r[1])
        else:
            nums.update(r)
    return nums, hl


if __name__ == "__main__":
    print(json.dumps(collect(), ensure_ascii=False, indent=1))
