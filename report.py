"""דוח בוקר יומי לרם - רץ ב-GitHub (בלי Claude, חוסך מכסה; ביקש רם 5.12.2026) ונשלח אליו בטלגרם דרך הבוט.
כדי לקבל את הדוח, רם לוחץ פעם אחת Start אצל הבוט @omdim_ram_menashe_bot. הבוט שומר את מזהה הצ'אט ב-state.json.
מכירות בוקפוד (מהמייל) נבדקות פעם בשבוע במשימה של Claude - לא כאן.
"""
import polite  # פניות מנומסות – ראו polite.py
import csv, datetime, json, os, urllib.parse, urllib.request
from pathlib import Path
import plan
import post

ROOT = Path(__file__).parent
TG = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
GH = os.environ.get("GITHUB_TOKEN", "").strip()
REPO = os.environ.get("GITHUB_REPOSITORY", "r0542829332-code/omdim-social")
BSKY = os.environ.get("BSKY_HANDLE", "").strip().lstrip("@")


def get(url, headers=None):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", **(headers or {})})
        with polite.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except Exception as e:
        print("נכשל:", url[:80], str(e)[:100])
        return None


def tg(method, **p):
    try:
        req = urllib.request.Request(f"https://api.telegram.org/bot{TG}/{method}", data=urllib.parse.urlencode(p).encode())
        with polite.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except Exception as e:
        print("טלגרם נכשל:", method, str(e)[:120])
        return None


def growth(now, before):
    try:
        now, before = float(now), float(before)
    except (TypeError, ValueError):
        return "אין עדיין השוואה"
    if before == 0:
        return "+חדש" if now > 0 else "ללא שינוי"
    g = (now - before) / before * 100
    return f"{g:+.1f}%"


def main():
    state = post.load_state()
    rows = list(csv.DictReader(open(ROOT / "stats" / "history.csv", encoding="utf-8")))
    last = rows[-1] if rows else {}
    prev = rows[-2] if len(rows) > 1 else {}
    week = rows[-8] if len(rows) > 7 else (rows[0] if rows else {})
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=2)).date()

    def line(name, key):
        v = last.get(key, "")
        if v in ("", None):
            return f"• {name}: לא נמדד"
        return f"• {name}: {v} | מאתמול {growth(v, prev.get(key))} | מהשבוע {growth(v, week.get(key))}"

    def num(k):
        try:
            return float(last.get(k) or 0)
        except ValueError:
            return 0.0
    views = num("fb_post_impressions_28d") + num("ig_views_28d") + num("yt_views_28d")  # חשיפות 28 יום בלבד; קודם נספרו כל הצפיות ביוטיוב מאז ומעולם (תוקן 1.1.2027, אישר רם)

    # מספרים מטלגרם ובלוסקיי (לא נשמרים ב-history.csv, נשמרים ב-state.json להשוואה)
    tg_count = None
    if TG:
        c = tg("getChatMemberCount", chat_id="@omdim_al_haraglayim")
        if c and c.get("ok"):
            tg_count = c["result"]
    bsky = None
    if BSKY:
        bsky = get("https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=" + urllib.parse.quote(BSKY if "." in BSKY else BSKY + ".bsky.social"))

    # סיכום מספרי של כל הרשתות (ביקש רם 6.12.2026)
    def n(row, k):
        try:
            return float(row.get(k) or 0)
        except (ValueError, AttributeError):
            return 0.0
    hist = state.get("net_totals", {})
    def back(days):
        return hist.get((today - datetime.timedelta(days=days)).isoformat(), {})
    parts = [("פייסבוק", n(last, "fb_followers")), ("אינסטגרם", n(last, "ig_followers")), ("יוטיוב", n(last, "yt_subscribers"))]
    if tg_count is not None:
        parts.append(("טלגרם", float(tg_count)))
    if bsky:
        parts.append(("בלוסקיי", float(bsky.get("followersCount", 0))))
    followers = sum(v for _, v in parts)
    views28 = n(last, "fb_post_impressions_28d") + n(last, "ig_views_28d")
    def tot(row):  # כשאין עדיין סיכום שמור - מחשבים מההיסטוריה (בלי טלגרם ובלוסקיי)
        ks = ("fb_followers", "ig_followers", "yt_subscribers")
        if not row or any(row.get(k) in ("", None) for k in ks):
            return None
        return sum(n(row, k) for k in ks)
    f_prev = back(1).get("followers", tot(prev))
    f_week = back(7).get("followers", tot(week))
    v_prev = n(prev, "fb_post_impressions_28d") + n(prev, "ig_views_28d") if prev else None
    v_week = n(week, "fb_post_impressions_28d") + n(week, "ig_views_28d") if week else None
    yt_new = n(last, "yt_views_total") - n(prev, "yt_views_total") if prev else None
    hist[today.isoformat()] = {"followers": followers, "views28": views28}
    state["net_totals"] = dict(sorted(hist.items())[-30:])
    summary = ["<b>📊 סיכום מספרי – כל הרשתות</b>",
               f"• סה\"כ עוקבים ומנויים: {followers:,.0f} | מאתמול {growth(followers, f_prev)} | מהשבוע {growth(followers, f_week)}",
               "  (" + ", ".join(f"{k} {v:,.0f}" for k, v in parts) + ")",
               f"• סה\"כ צפיות 28 יום (פייסבוק + אינסטגרם): {views28:,.0f} | מאתמול {growth(views28, v_prev)} | מהשבוע {growth(views28, v_week)}"]
    if yt_new is not None:
        summary.append(f"• צפיות חדשות ביוטיוב מאתמול: {yt_new:+,.0f}")
    summary.append(f"• תוכן שפורסם: {n(last, 'feed_episodes'):.0f} פרקים בפיד, {n(last, 'yt_videos'):.0f} סרטונים ביוטיוב, {n(last, 'ig_posts'):.0f} פוסטים באינסטגרם")
    out = [f"☀️ <b>דוח בוקר – {today.day}.{today.month}.{today.year}</b>",
           f"🎯 {views / 1_000_000 * 100:.2f}% מיעד המיליון (חשיפות 28 יום: פייסבוק + אינסטגרם + יוטיוב)", ""]
    if last.get("date") != today.isoformat():
        out.append(f"(הנתונים מ-{last.get('date', '?')})")
    out += summary + [""]

    out += ["<b>🎧 ספרי שמע ופודקאסט</b>", line("פרקים בפיד", "feed_episodes"),
            line("מנויים ביוטיוב", "yt_subscribers"), line("צפיות ביוטיוב (סה\"כ)", "yt_views_total")]
    za = json.loads((ROOT / "zchut" / "audio" / "status.json").read_text(encoding="utf-8")) if (ROOT / "zchut" / "audio" / "status.json").exists() else {"parts": {}}
    done = sum(1 for v in za["parts"].values() if v["status"] == "done")
    waiting = [k for k, v in za["parts"].items() if v["status"] == "emailed"]
    out.append(f"• \"זכות, לא בושה\" כספר שמע: {done} חלקים הוקראו" + (f" | חלק {', '.join(waiting)} מחכה לאישור שלך במייל" if waiting else ""))

    out += ["", "<b>📱 רשתות</b>", line("עוקבים בפייסבוק", "fb_followers"), line("צפיות בפייסבוק 28 יום", "fb_post_impressions_28d"),
            line("פוסטים שפורסמו בפייסבוק (7 ימים)", "fb_posts_7d"),
            line("עוקבים באינסטגרם", "ig_followers"), line("צפיות באינסטגרם 28 יום", "ig_views_28d")]
    if tg_count is not None:
        out.append(f"• מנויים בערוץ הטלגרם: {tg_count}")
    if bsky:
        out.append(f"• בלוסקיי (The Daughters of Dinah): {bsky.get('followersCount', 0)} עוקבים, {bsky.get('postsCount', 0)} פוסטים")

    out += ["", "<b>📖 ספרים ובלוגים</b>"]
    zs = json.loads((ROOT / "zchut" / "status.json").read_text(encoding="utf-8")) if (ROOT / "zchut" / "status.json").exists() else {}
    if zs:
        out.append(f"• \"זכות, לא בושה\": {zs.get('pages', '?')} עמודים | פרק אחרון: {zs.get('last_chapter', '')}")
    blogs = {}
    for name, blog, key in (("בלוג עומדים על הרגליים", "omdim-al-haraglayim", "blog_omdim"), ("בלוג סל שיקום", "salshikum", "blog_zchut")):
        j = get(f"https://{blog}.blogspot.com/feeds/posts/default?alt=json&max-results=1")
        if j:
            blogs[key] = int(j['feed']['openSearch$totalResults']['$t'])
            out.append(f"• {name}: {blogs[key]} פוסטים")

    out += plan.report_lines(state)

    # פרסומים אוטומטיים שנכשלו ב-24 השעות האחרונות
    bad = None
    if GH:
        since = (datetime.datetime.utcnow() - datetime.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        r = get(f"https://api.github.com/repos/{REPO}/actions/runs?per_page=50&created=>{since}", {"Authorization": f"Bearer {GH}"})
        if r:
            bad = sorted({x["name"] for x in r.get("workflow_runs", []) if x.get("conclusion") == "failure"})
            out += ["", "<b>⚙️ פרסום אוטומטי</b>", "• הכל עבד תקין ✅" if not bad else "• יש להתייחס: נכשלו – " + ", ".join(bad)]
    ga = []
    try:
        import ga_stats
        ga = ga_stats.lines()
        out += ga
    except Exception as e:
        print("Analytics:", e)

    # לוח המחוונים באתר (ביקש רם 7.12.2026) – לא עוצר את הדוח אם נכשל
    try:
        import dashboard
        th_followers = None
        th = os.environ.get("THREADS_TOKEN", "").strip()
        if th:
            j = get("https://graph.threads.net/v1.0/me/threads_insights?metric=followers_count&access_token=" + urllib.parse.quote(th))
            try:
                th_followers = j["data"][0]["total_value"]["value"]
            except (TypeError, KeyError, IndexError):
                print("ת'רדס: אין הרשאה לקרוא עוקבים")
        xn, hl = {}, {}
        try:
            import extra_stats
            xn, hl = extra_stats.collect()
        except Exception as e:
            print("תוספות:", e)
        dashboard.write(
            extra={**xn, "tg_members": tg_count, "th_followers": th_followers,
                   "bsky_followers": (bsky or {}).get("followersCount"),
                   "bsky_posts": (bsky or {}).get("postsCount"), **blogs},
            status={"audio_done": done, "audio_waiting": waiting,
                    "zchut_pages": zs.get("pages"), "zchut_last": zs.get("last_chapter", ""),
                    "failed": bad, "visitors": [x.replace("<b>", "").replace("</b>", "") for x in ga if x.strip()],
                    "highlights": hl})
        # התראה על הצלחות: מחוון שעבר יעד (10, 25, 50, 100, 250...) מאתמול להיום
        wins = dashboard.milestones()
        if wins:
            text_wins = ["🎉 <b>הצלחות חדשות!</b>"] + [f"• {w}" for w in wins] + [""]
            out[3:3] = text_wins
    except Exception as e:
        print("לוח מחוונים:", e)
    out += ["", "מכירות בוקפוד: בדוח השבועי ביום ראשון.", "הורדות הפודקאסט נספרות מ-7.12 במונה OP3 (אפל, אמזון ושאר האפליקציות). ספוטיפיי שומר עותק משלו ולכן לא נספר שם.", "לא נמדד: מכירות פוראוור."]
    text = "\n".join(out)
    (ROOT / "stats" / "daily_report.md").write_text(text + "\n", encoding="utf-8")
    print(text)

    post.save_state(state)
    if not TG or os.environ.get("DASH_ONLY"):  # עדכון הלוח בלבד, בלי לשלוח שוב את הדוח בטלגרם
        return
    chat = state.get("report_chat")
    if not chat:  # רם נרשם דרך t.me/omdim_ram_menashe_bot?start=report – challenge.py שומר את זה מוצפן
        try:
            import challenge
            chat = challenge.load().get("report_chat")
        except Exception as e:
            print("קריאת מזהה הצ'אט נכשלה:", e)
    if not chat:
        print("רם עוד לא נרשם לדוח בבוט (start=report) - הדוח נשמר רק ב-stats/daily_report.md"); return
    r = tg("sendMessage", chat_id=chat, text=text, parse_mode="HTML", disable_web_page_preview="true")
    print("נשלח בטלגרם" if r and r.get("ok") else f"שליחה נכשלה: {r}")


if __name__ == "__main__":
    main()
