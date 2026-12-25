"""נתוני Google Analytics לדוח הבוקר: מבקרים לפי ערוץ ולחיצות על קנייה והרצאות, אתמול ו-7 ימים.
עובד רק אם הוגדר ב-GitHub הסוד GA_SA_KEY (קובץ JSON של חשבון השירות ga-reader, הרשאת צפייה בלבד).
בלי הסודות – מחזיר רשימה ריקה והדוח ממשיך כרגיל."""
import json, os

NAMES = {"facebook": "פייסבוק", "m.facebook.com": "פייסבוק", "l.facebook.com": "פייסבוק", "lm.facebook.com": "פייסבוק",
         "instagram": "אינסטגרם", "l.instagram.com": "אינסטגרם", "telegram": "טלגרם", "threads": "Threads",
         "youtube": "יוטיוב", "youtube.com": "יוטיוב", "pinterest": "פינטרסט", "pinterest.com": "פינטרסט",
         "bluesky": "בלוסקיי", "bsky.app": "בלוסקיי", "go.bsky.app": "בלוסקיי", "t.me": "טלגרם", "web.telegram.org": "טלגרם", "google": "חיפוש בגוגל", "(direct)": "ישיר",
         "omdim-al-haraglayim.blogspot.com": "הבלוג", "salshikum.blogspot.com": "בלוג סל שיקום"}
CLICKS = {"bookpod_click": "בוקפוד", "buy_click": "קנייה", "lecture_click": "הרצאות", "whatsapp_click": "וואטסאפ",
          "join_click": "ד\"ר סבתא", "rate_click": "דירוג", "review_click": "ביקורת באמזון"}
MESER = {"meser_share_click": "שיתופים", "meser_gate_shown": "הגיעו להרשמה", "meser_register_click": "פתחו טופס הרשמה",
         "meser_registered": "לחצו נרשמתי", "meser_special_moment": "רגע מיוחד",
         "meser_rate": "דירוגי מסרים", "meser_feedback_click": "פתחו טופס משוב",
         "meser_join_click": "לחצו הירשם למסר יומי", "meser_gift_click": "לחצו על המתנה (ניוזלטר)"}


SKIP_APPS = {"apps", "books"}  # בסרגל, אבל הם רשימות ולא אפליקציות


def apps():
    """(תיקייה, שם) לכל אפליקציה בסרגל המשותף docs/apps.js."""
    import re
    from pathlib import Path
    js = (Path(__file__).parent / "docs" / "apps.js").read_text(encoding="utf-8")
    return [(a, b) for a, b in re.findall(r'\["([a-z0-9-]+)","([^"]+)"', js) if a not in SKIP_APPS]


def lines():
    key, prop = os.environ.get("GA_SA_KEY"), (os.environ.get("GA_PROPERTY_ID") or "567148500").strip()  # נכס "נכסי רם מנשה – אתר ובלוגים"
    if not key or not prop:
        return []
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession
        cred = service_account.Credentials.from_service_account_info(json.loads(key), scopes=["https://www.googleapis.com/auth/analytics.readonly"])
        s = AuthorizedSession(cred)
        url = f"https://analyticsdata.googleapis.com/v1beta/properties/{prop}:runReport"

        def run(body):
            r = s.post(url, json=body, timeout=60)
            r.raise_for_status()
            return r.json().get("rows", [])

        out = ["", "<b>🌐 מבקרים באתר ובבלוגים</b>"]
        for label, start in (("אתמול", "yesterday"), ("7 ימים", "7daysAgo")):
            rows = run({"dateRanges": [{"startDate": start, "endDate": "yesterday"}], "dimensions": [{"name": "sessionSource"}],
                        "metrics": [{"name": "activeUsers"}], "limit": 50})
            agg = {}
            for r in rows:
                src = r["dimensionValues"][0]["value"].lower()
                agg[NAMES.get(src, src)] = agg.get(NAMES.get(src, src), 0) + int(r["metricValues"][0]["value"])
            total = sum(agg.values())
            top = ", ".join(f"{k} {v}" for k, v in sorted(agg.items(), key=lambda x: -x[1])[:5])
            out.append(f"• {label}: {total} מבקרים" + (f" ({top})" if top else ""))
        rows = run({"dateRanges": [{"startDate": "7daysAgo", "endDate": "yesterday"}], "dimensions": [{"name": "eventName"}],
                    "metrics": [{"name": "eventCount"}], "dimensionFilter": {"filter": {"fieldName": "eventName",
                    "inListFilter": {"values": list(CLICKS)}}}})
        cl = ", ".join(f"{CLICKS[r['dimensionValues'][0]['value']]} {r['metricValues'][0]['value']}" for r in rows)
        out.append("• לחיצות ב-7 ימים: " + (cl or "עוד אין"))
        # מונה ביקורים לכל אפליקציה (ביקש רם 25.12.2026): כמה מבקרים בכל אפליקציה, כדי לדעת איזו מביאה אנשים.
        # רשימת האפליקציות נקראת מ-docs/apps.js, כך שאפליקציה חדשה בסרגל נכנסת לדוח מעצמה.
        try:
            out.append("<b>📱 מבקרים באפליקציות</b> (אתמול / 7 ימים)")
            rows_out = []
            for slug, name in apps():
                pf = {"filter": {"fieldName": "pagePath", "stringFilter": {"matchType": "CONTAINS", "value": f"/{slug}/"}}}
                r = run({"dateRanges": [{"startDate": "yesterday", "endDate": "yesterday", "name": "d1"},
                                        {"startDate": "7daysAgo", "endDate": "yesterday", "name": "d7"}],
                         "metrics": [{"name": "activeUsers"}], "dimensionFilter": pf})
                got = {x["dimensionValues"][0]["value"]: int(x["metricValues"][0]["value"]) for x in r if x.get("dimensionValues")}
                rows_out.append((got.get("d7", 0), got.get("d1", 0), name))
            for d7, d1, name in sorted(rows_out, key=lambda x: -x[0]):
                out.append(f"• {name}: {d1} / {d7}")
            ev = run({"dateRanges": [{"startDate": "7daysAgo", "endDate": "yesterday"}], "dimensions": [{"name": "eventName"}],
                      "metrics": [{"name": "eventCount"}], "dimensionFilter": {"filter": {"fieldName": "eventName",
                      "inListFilter": {"values": list(MESER)}}}})
            evs = ", ".join(f"{MESER[x['dimensionValues'][0]['value']]} {x['metricValues'][0]['value']}" for x in ev)
            out.append("• מסר השעה, פעולות ב-7 ימים: " + (evs or "עוד אין"))
        except Exception as e:
            print("Analytics apps:", e)
        return out
    except Exception as e:
        print("Analytics:", e)
        return ["", "• נתוני Analytics לא נקראו היום (יש להתייחס: לבדוק את מפתח הגישה)"]
