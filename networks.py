"""פרסום תמונה + טקסט ברשתות, דרך החיבורים הקיימים בלבד (FB_PAGE_TOKEN, IG_USER_ID, THREADS_TOKEN, TELEGRAM_BOT_TOKEN).
כל פונקציה מחזירה מזהה פוסט, או זורקת שגיאה. כל הפניות עוברות דרך polite.py."""
import json, os, time, urllib.error, urllib.parse
from pathlib import Path
import polite, post

TG = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TH = os.environ.get("THREADS_TOKEN", "").strip()
TG_CHAT = os.environ.get("TELEGRAM_CHAT", "@omdim_al_haraglayim").strip()


def available():
    r = []
    if post.FB_PAGE_ID and post.FB_TOKEN:
        r.append("facebook")
    if post.IG_USER_ID and post.FB_TOKEN:
        r.append("instagram")
    if TH:
        r.append("threads")
    if TG:
        r.append("telegram")
    return r


def cut(text, limit):
    """מקצר טקסט בגבול מילה."""
    return text if len(text) <= limit else text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,.–-") + "…"


def _call(url, **p):
    try:
        with polite.urlopen(url, data=urllib.parse.urlencode(p).encode(), timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode('utf-8', 'ignore')[:300]}")


def facebook(image_url, text):
    r = post.graph_post(f"{post.FB_PAGE_ID}/photos", {"url": image_url, "message": text})
    return r.get("post_id") or r.get("id")


def instagram(image_url, text):
    c = post.graph_post(f"{post.IG_USER_ID}/media", {"image_url": image_url, "caption": text[:2200]})
    for _ in range(30):
        st = post.graph_get(c["id"], {"fields": "status_code"}).get("status_code")
        if st == "FINISHED":
            break
        if st == "ERROR":
            raise RuntimeError("אינסטגרם לא הצליח לעבד את התמונה")
        time.sleep(5)
    return post.graph_post(f"{post.IG_USER_ID}/media_publish", {"creation_id": c["id"]}).get("id")


def threads(body, tail):
    """עד 500 תווים: הגוף מתקצר, הסיומת (מקור/קישור) תמיד נשארת שלמה."""
    c = _call("https://graph.threads.net/v1.0/me/threads", media_type="TEXT",
              text=cut(body, 498 - len(tail)) + "\n\n" + tail, access_token=TH)
    time.sleep(5)
    return _call("https://graph.threads.net/v1.0/me/threads_publish", creation_id=c["id"], access_token=TH)["id"]


def telegram(image_file, body, tail):
    """תמונה עם כיתוב (עד 1,024 תווים). התמונה נשלחת כקובץ – טלגרם לא מצליח להוריד מכתובות של GitHub Releases (16.12.2026)."""
    b = "----tg" + str(int(time.time()))
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
             for k, v in {"chat_id": TG_CHAT, "caption": cut(body, 1000 - len(tail)) + "\n\n" + tail}.items()]
    parts.append(f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="photo.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode()
                 + Path(image_file).read_bytes() + f"\r\n--{b}--\r\n".encode())
    try:
        r = json.loads(post.http(f"https://api.telegram.org/bot{TG}/sendPhoto", data=b"".join(parts),
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"}))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode('utf-8', 'ignore')[:300]}")
    return r["result"]["message_id"]
