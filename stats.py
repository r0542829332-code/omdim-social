#!/usr/bin/env python3
"""
איסוף נתוני התקדמות יומי לערוץ "עומדים על הרגליים" – בלי דפדפן.

קורא נתונים מפייסבוק, מאינסטגרם, מיוטיוב, מהפיד ומאפל פודקאסטים,
ומוסיף שורה אחת ליום לקובץ stats/history.csv (אם כבר יש שורה מהיום, היא מתעדכנת).
גם שומר את הפוסטים המתוזמנים בעמוד הפייסבוק ב-stats/scheduled.json.
ערך שלא הצלחנו לקרוא נשאר ריק, והסיבה נרשמת בעמודה errors.

ספוטיפיי לא מאפשר לקרוא מספרי האזנות מבחוץ, ולכן אין כאן נתון כזה.
"""
import polite  # פניות מנומסות – ראו polite.py
import csv
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "stats"
GRAPH = "https://graph.facebook.com/v21.0"
FB_PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
FB_TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
IG_USER_ID = os.environ.get("IG_USER_ID", "").strip()
YT_CID = os.environ.get("YT_CLIENT_ID", "").strip()
YT_SECRET = os.environ.get("YT_CLIENT_SECRET", "").strip()
YT_REFRESH = os.environ.get("YT_REFRESH_TOKEN", "").strip()
YT_API_KEY = os.environ.get("YT_API_KEY", "").strip()  # מפתח לקריאה בלבד של נתונים ציבוריים
YT_CHANNEL = "UCp42msKfLL-Tm70Fm-X0PCQ"

FIELDS = [
    "date", "fb_followers", "fb_post_impressions_28d", "fb_video_views_28d",
    "ig_followers", "ig_posts", "ig_reach_28d", "ig_views_28d",
    "yt_subscribers", "yt_views_total", "yt_videos",
    "feed_episodes", "apple_listed", "fb_scheduled_14d", "fb_posts_7d",
    "yt_views_28d", "yt_minutes_28d", "yt_subs_gained_28d",
    # 28 הימים שלפני 28 האחרונים – להשוואה בסקירת הנכסים (ביקש רם 1.1.2027)
    "yt_views_prev28", "yt_minutes_prev28", "yt_subs_gained_prev28",
    "fb_impressions_prev28", "ig_reach_prev28", "ig_views_prev28", "errors",
]
errors = []


def get(url, params=None, headers=None, data=None):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    r = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with polite.urlopen(r, timeout=60) as resp:
            return json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode()[:200]}")


def safe(name, fn):
    try:
        return fn()
    except Exception as e:  # נתון אחד שנכשל לא עוצר את השאר
        errors.append(f"{name}: {str(e)[:120]}")
        return None


def graph(path, **params):
    params["access_token"] = FB_TOKEN
    return get(f"{GRAPH}/{path}", params)


def insight_sum(obj_id, metric, days=28, offset=0, **extra):
    """סכום של מדד יומי ב-28 הימים האחרונים (offset=28: ב-28 הימים שלפניהם)."""
    until = int(dt.datetime.now(dt.timezone.utc).timestamp()) - offset * 86400
    since = until - days * 86400
    data = graph(f"{obj_id}/insights", metric=metric, period="day", since=since, until=until, **extra)
    total = 0
    for m in data.get("data", []):
        for v in m.get("values", []):
            if isinstance(v.get("value"), (int, float)):
                total += v["value"]
    return total


def ig_total(metric, offset=0):
    until = int(dt.datetime.now(dt.timezone.utc).timestamp()) - offset * 86400
    since = until - 28 * 86400
    data = graph(f"{IG_USER_ID}/insights", metric=metric, period="day", metric_type="total_value",
                 since=since, until=until)
    for m in data.get("data", []):
        return (m.get("total_value") or {}).get("value")
    return None


def yt_stats():
    if YT_API_KEY:
        d = get("https://www.googleapis.com/youtube/v3/channels",
                {"part": "statistics", "id": YT_CHANNEL, "key": YT_API_KEY})
        return d["items"][0]["statistics"]
    body = urllib.parse.urlencode({"client_id": YT_CID, "client_secret": YT_SECRET,
                                   "refresh_token": YT_REFRESH, "grant_type": "refresh_token"}).encode()
    tok = get("https://oauth2.googleapis.com/token", data=body)["access_token"]
    d = get("https://www.googleapis.com/youtube/v3/channels",
            {"part": "statistics", "mine": "true"}, headers={"Authorization": f"Bearer {tok}"})
    return d["items"][0]["statistics"]


def scheduled_posts():
    posts = graph(f"{FB_PAGE_ID}/scheduled_posts", fields="message,scheduled_publish_time", limit=100)
    items = posts.get("data", [])
    (OUT / "scheduled.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    now = dt.datetime.now(dt.timezone.utc)
    days = set()
    for p in items:
        t = p.get("scheduled_publish_time")
        if isinstance(t, (int, float)):
            t = dt.datetime.fromtimestamp(t, dt.timezone.utc)
        else:
            t = dt.datetime.fromisoformat(str(t).replace("+0000", "+00:00"))
        if now <= t <= now + dt.timedelta(days=14):
            days.add(t.date())
    return len(days)


def yt_token():
    body = urllib.parse.urlencode({"client_id": YT_CID, "client_secret": YT_SECRET,
                                   "refresh_token": YT_REFRESH, "grant_type": "refresh_token"}).encode()
    return get("https://oauth2.googleapis.com/token", data=body)["access_token"]


def yt_analytics():
    """נתוני YouTube Analytics (הרשאת yt-analytics.readonly): צפיות, דקות צפייה ומנויים ב-28 יום, והסרטונים המובילים."""
    tok = yt_token()
    h = {"Authorization": f"Bearer {tok}"}
    end = dt.date.today()
    start = end - dt.timedelta(days=28)
    base = {"ids": "channel==MINE", "startDate": start.isoformat(), "endDate": end.isoformat()}
    tot = get("https://youtubeanalytics.googleapis.com/v2/reports",
              {**base, "metrics": "views,estimatedMinutesWatched,subscribersGained,averageViewDuration"}, headers=h)
    r = (tot.get("rows") or [[0, 0, 0, 0]])[0]
    top = get("https://youtubeanalytics.googleapis.com/v2/reports",
              {**base, "dimensions": "video", "metrics": "views,estimatedMinutesWatched",
               "sort": "-views", "maxResults": 5}, headers=h).get("rows") or []
    src = get("https://youtubeanalytics.googleapis.com/v2/reports",
              {**base, "dimensions": "insightTrafficSourceType", "metrics": "views", "sort": "-views"}, headers=h).get("rows") or []
    titles = {}
    if top:
        v = get("https://www.googleapis.com/youtube/v3/videos",
                {"part": "snippet", "id": ",".join(t[0] for t in top)}, headers=h)
        titles = {i["id"]: i["snippet"]["title"] for i in v.get("items", [])}
    # 28 הימים שלפני כן – פנייה אחת נוספת ביום, להשוואה בסקירת הנכסים
    p_end = start - dt.timedelta(days=1)
    p = get("https://youtubeanalytics.googleapis.com/v2/reports",
            {"ids": "channel==MINE", "startDate": (p_end - dt.timedelta(days=27)).isoformat(), "endDate": p_end.isoformat(),
             "metrics": "views,estimatedMinutesWatched,subscribersGained"}, headers=h)
    pr = (p.get("rows") or [[0, 0, 0]])[0]
    out = {"from": start.isoformat(), "to": end.isoformat(), "views": r[0], "minutes": r[1],
           "prev28": {"views": pr[0], "minutes": pr[1], "subs_gained": pr[2]},
           "subs_gained": r[2], "avg_view_seconds": r[3],
           "top_videos": [{"title": titles.get(t[0], t[0]), "url": f"https://youtu.be/{t[0]}", "views": t[1], "minutes": t[2]} for t in top],
           "traffic_sources": [{"source": t[0], "views": t[1]} for t in src]}
    (OUT / "yt_analytics.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def main():
    OUT.mkdir(exist_ok=True)
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=2))).date().isoformat()
    row = {k: "" for k in FIELDS}
    row["date"] = today

    if FB_TOKEN and FB_PAGE_ID:
        page = safe("fb_page", lambda: graph(FB_PAGE_ID, fields="followers_count,fan_count")) or {}
        row["fb_followers"] = page.get("followers_count", page.get("fan_count", ""))
        row["fb_post_impressions_28d"] = safe("fb_impressions", lambda: insight_sum(FB_PAGE_ID, "page_media_view"))
        row["fb_impressions_prev28"] = safe("fb_impressions_prev28", lambda: insight_sum(FB_PAGE_ID, "page_media_view", offset=28))
        row["fb_video_views_28d"] = safe("fb_video_views", lambda: insight_sum(FB_PAGE_ID, "page_video_views"))
        row["fb_scheduled_14d"] = safe("fb_scheduled", scheduled_posts)
        since7 = int(dt.datetime.now(dt.timezone.utc).timestamp()) - 7 * 86400
        row["fb_posts_7d"] = safe("fb_posts_7d", lambda: len(graph(f"{FB_PAGE_ID}/published_posts", fields="id", since=since7, limit=100).get("data", [])))
    else:
        errors.append("fb: חסרים מפתחות")

    if FB_TOKEN and IG_USER_ID:
        ig = safe("ig_user", lambda: graph(IG_USER_ID, fields="followers_count,media_count")) or {}
        row["ig_followers"] = ig.get("followers_count", "")
        row["ig_posts"] = ig.get("media_count", "")
        row["ig_reach_28d"] = safe("ig_reach", lambda: ig_total("reach"))
        row["ig_views_28d"] = safe("ig_views", lambda: ig_total("views"))
        row["ig_reach_prev28"] = safe("ig_reach_prev28", lambda: ig_total("reach", offset=28))
        row["ig_views_prev28"] = safe("ig_views_prev28", lambda: ig_total("views", offset=28))

    if YT_API_KEY or (YT_CID and YT_REFRESH):
        s = safe("youtube", yt_stats) or {}
        row["yt_subscribers"] = s.get("subscriberCount", "")
        row["yt_views_total"] = s.get("viewCount", "")
        row["yt_videos"] = s.get("videoCount", "")
    if YT_CID and YT_REFRESH:
        a = safe("yt_analytics", yt_analytics) or {}
        row["yt_views_28d"] = a.get("views", "")
        row["yt_minutes_28d"] = a.get("minutes", "")
        row["yt_subs_gained_28d"] = a.get("subs_gained", "")
        pv = a.get("prev28") or {}
        row["yt_views_prev28"] = pv.get("views", "")
        row["yt_minutes_prev28"] = pv.get("minutes", "")
        row["yt_subs_gained_prev28"] = pv.get("subs_gained", "")

    if row["yt_videos"] in ("", None):
        # בלי הרשאת קריאה: הפיד הציבורי של הערוץ מראה עד 15 סרטונים אחרונים
        def yt_public():
            r = urllib.request.Request("https://www.youtube.com/feeds/videos.xml?channel_id=UCp42msKfLL-Tm70Fm-X0PCQ",
                                       headers={"User-Agent": "Mozilla/5.0"})
            with polite.urlopen(r, timeout=60) as resp:
                n = resp.read().decode("utf-8", "ignore").count("<entry>")
            return f"{n}+" if n >= 15 else n
        row["yt_videos"] = safe("yt_public", yt_public)

    feed = (ROOT / "docs" / "feed.xml")
    if feed.exists():
        row["feed_episodes"] = feed.read_text(encoding="utf-8").count("<item>")

    def apple():
        d = get("https://itunes.apple.com/search", {"term": "עומדים על הרגליים", "media": "podcast", "country": "IL"})
        return 1 if any(re.search("רם|Menashe|עומדים", r.get("collectionName", "") + r.get("artistName", ""))
                        for r in d.get("results", [])) else 0
    row["apple_listed"] = safe("apple", apple)

    row = {k: ("" if v is None else v) for k, v in row.items()}
    row["errors"] = " | ".join(errors)

    path = OUT / "history.csv"
    rows = []
    if path.exists():
        with path.open(encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if r.get("date") != today]
    rows.append(row)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    # גרסה בעברית בלי עמודת השגיאות, בשביל הגיליון בגוגל (IMPORTDATA)
    he = ["תאריך", "עוקבים בפייסבוק", "צפיות בפייסבוק 28 יום", "צפיות וידאו בפייסבוק 28 יום",
          "עוקבים באינסטגרם", "פוסטים באינסטגרם", "חשיפה באינסטגרם 28 יום", "צפיות באינסטגרם 28 יום",
          "מנויים ביוטיוב", "צפיות ביוטיוב (סך הכול)", "סרטונים ביוטיוב",
          "פרקים בפיד", "מופיע באפל (1=כן)", "ימים עם פוסט מתוזמן (14 יום)", "פוסטים שפורסמו בפייסבוק (7 ימים)",
          "צפיות ביוטיוב 28 יום", "דקות צפייה ביוטיוב 28 יום", "מנויים חדשים ביוטיוב 28 יום",
          "צפיות ביוטיוב 28 יום קודמים", "דקות צפייה ביוטיוב 28 יום קודמים", "מנויים חדשים ביוטיוב 28 יום קודמים",
          "צפיות בפייסבוק 28 יום קודמים", "חשיפה באינסטגרם 28 יום קודמים", "צפיות באינסטגרם 28 יום קודמים"]
    with (OUT / "sheet.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(he)
        for r in rows:
            w.writerow([r.get(k, "") for k in FIELDS[:-1]])
    print(json.dumps(row, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
