"""פנייה מנומסת לשירותים חיצוניים – כדי לא להיחסם בגלל עומס פניות.

כל הסקריפטים קוראים ל-polite.urlopen במקום urllib.request.urlopen.
הכללים (לפי תנאי השימוש של Google/Gemini, YouTube, Meta/Threads/Instagram, Telegram, Bluesky, Spotify):
  1. מרווח מינימלי בין פניות לאותו שרת (MIN_GAP שניות).
  2. תשובה 429 (יותר מדי פניות) או 503: מחכים בדיוק כמה שהשרת ביקש (Retry-After / retryDelay / retry_after)
     ומנסים שוב לכל היותר MAX_RETRIES פעמים. אם השרת מבקש להמתין יותר מ-MAX_WAIT – מפסיקים ולא מציפים.
  3. מכסה יומית (per day / daily) – מפסיקים מיד, לא מנסים שוב.
  4. פרסום (POST/PUT/DELETE) לא נשלח שוב אחרי תקלת רשת או 5xx – אולי כבר פורסם, ופרסום כפול הוא ספאם.
     רק 429/503, שבהן השרת דחה את הבקשה בוודאות, מותר לנסות שוב.
  5. בקשת קריאה (GET) מותר לנסות שוב גם אחרי 5xx/תקלת רשת, בהמתנה הולכת וגדלה.
     כך גם בקשת POST שהקוד הקורא מסמן idempotent=True – בקשה שאינה מפרסמת דבר ובטוח לחזור עליה
     (למשל getUpdates בטלגרם, שרק קורא הודעות).
"""
import email.utils, json, random, re, sys, threading, time, urllib.error, urllib.parse, urllib.request

MIN_GAP = 2.0       # שניות בין פניות לאותו שרת
MAX_RETRIES = 2     # ניסיונות חוזרים לכל היותר
MAX_WAIT = 300      # המתנה ארוכה מזה = מפסיקים ומדווחים
_last, _lock = {}, threading.Lock()


def _host(req):
    return urllib.parse.urlsplit(req.full_url if isinstance(req, urllib.request.Request) else req).netloc


def _method(req, data):
    if isinstance(req, urllib.request.Request):
        return req.get_method()
    return "POST" if data is not None else "GET"


def _space(host):
    with _lock:
        wait = _last.get(host, 0) + MIN_GAP - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.monotonic()


def _retry_after(err, body):
    h = err.headers.get("Retry-After") if err.headers else None
    if h:
        if h.strip().isdigit():
            return int(h)
        try:
            return max(0, email.utils.parsedate_to_datetime(h).timestamp() - time.time())
        except Exception:
            pass
    m = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', body) or re.search(r'"retry_after"\s*:\s*(\d+)', body)
    return float(m.group(1)) if m else None


def urlopen(req, data=None, timeout=60, idempotent=None):
    host, method = _host(req), _method(req, data)
    safe = (method == "GET") if idempotent is None else idempotent  # מותר לנסות שוב בלי חשש לכפילות
    for attempt in range(MAX_RETRIES + 1):
        _space(host)
        try:
            return urllib.request.urlopen(req, data=data, timeout=timeout)
        except urllib.error.HTTPError as e:
            if attempt == MAX_RETRIES or e.code not in (429, 500, 502, 503, 504):
                raise
            body = e.read().decode("utf-8", "replace")[:2000]
            # מחזירים את הגוף כדי שהקוד הקורא עדיין יוכל לקרוא אותו
            e.read = lambda b=body.encode(): b
            if e.code == 429 and re.search(r"per ?day|daily|PerDay", body, re.I):
                raise  # מכסה יומית – לא מנסים שוב; הקוד הקורא מזהה את זה מגוף התשובה
            if e.code not in (429, 503) and not safe:
                raise  # פרסום לא נשלח שוב אחרי שגיאת שרת – אולי כבר עבר
            wait = _retry_after(e, body)
            if wait is None:
                wait = 30 * (2 ** attempt)
            if wait > MAX_WAIT:
                raise
            wait += random.uniform(0, 3)
            print(f"[polite] {host} HTTP {e.code} – ממתין {wait:.0f} שניות לפני ניסיון {attempt + 2}", file=sys.stderr)
            time.sleep(wait)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if not safe or attempt == MAX_RETRIES:
                raise
            wait = 15 * (attempt + 1)
            print(f"[polite] {host} תקלת רשת ({e}) – ממתין {wait} שניות לפני ניסיון {attempt + 2}", file=sys.stderr)
            time.sleep(wait)
