"""בדיקה שבועית של מפתחות הגישה (פייסבוק, אינסטגרם, Threads, יוטיוב, Gemini).
מדפיס שורה לכל בעיה, ושולח לרם הודעה בטלגרם אם יש משהו לתקן.
לא משנה ולא מפרסם שום דבר."""
import polite  # פניות מנומסות – ראו polite.py
import json, os, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

E = os.environ.get
WARN_DAYS = 14


def get(url, data=None):
    try:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None)
        with polite.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"error": str(e)}


def days_left(ts):
    return int((ts - time.time()) // 86400) if ts else None


def main():
    bad = []
    fb = E("FB_PAGE_TOKEN")
    if fb:
        c, j = get(f"https://graph.facebook.com/v21.0/debug_token?input_token={fb}&access_token={fb}")
        d = j.get("data", {})
        if c != 200 or not d.get("is_valid"):
            bad.append("מפתח פייסבוק לא תקף – צריך לחדש אותו (פייסבוק ואינסטגרם לא יפרסמו)")
        else:
            for k, name in (("expires_at", "מפתח פייסבוק"), ("data_access_expires_at", "הרשאת הגישה לנתונים בפייסבוק")):
                n = days_left(d.get(k) or 0)
                if n is not None and n <= WARN_DAYS:
                    bad.append(f"{name} יפוג בעוד {max(n, 0)} ימים – כדאי לחדש מראש")
        ig = E("IG_USER_ID")
        if ig:
            c, j = get(f"https://graph.facebook.com/v21.0/{ig}?fields=username&access_token={fb}")
            if c != 200:
                bad.append("החיבור לאינסטגרם לא עובד – צריך לחדש את המפתח")
    th = E("THREADS_TOKEN")
    if th:
        c, j = get(f"https://graph.threads.net/v1.0/me?fields=id&access_token={th}")
        if c != 200:
            bad.append("מפתח Threads לא תקף – צריך לחדש אותו")
    if E("YT_REFRESH_TOKEN") and E("YT_CLIENT_ID"):
        c, j = get("https://oauth2.googleapis.com/token", {"client_id": E("YT_CLIENT_ID"), "client_secret": E("YT_CLIENT_SECRET", ""),
                                                           "refresh_token": E("YT_REFRESH_TOKEN"), "grant_type": "refresh_token"})
        if c != 200 or "access_token" not in j:
            bad.append("החיבור ליוטיוב לא עובד – צריך לחבר מחדש")
    g = E("GEMINI_API_KEY")
    if g:
        c, j = get(f"https://generativelanguage.googleapis.com/v1beta/models?key={g}&pageSize=1")
        if c != 200:
            bad.append("מפתח Gemini לא עובד – הכתיבה וההקראה האוטומטיות ייעצרו")
    for b in bad:
        print("- " + b)
    tg = E("TELEGRAM_BOT_TOKEN")
    st = Path(__file__).parent / "state.json"
    chat = json.loads(st.read_text(encoding="utf-8")).get("report_chat") if st.exists() else None
    if bad and tg and chat:
        text = "🔧 בדיקת המפתחות השבועית מצאה דברים לחדש:\n" + "\n".join("• " + b for b in bad) + "\n\nאפשר להעביר את ההודעה הזו ל-Claude, והוא ידריך אותך."
        get(f"https://api.telegram.org/bot{tg}/sendMessage", {"chat_id": chat, "text": text})
    if not bad:
        print("כל המפתחות תקינים")


if __name__ == "__main__":
    main()
