#!/usr/bin/env python3
"""מפרסם באינסטגרם את פוסט החנוכה של היום (פוסט אחד ביום, לפי התאריך). אושר ע"י רם 3.12.2026."""
import datetime, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import post
D = Path(__file__).resolve().parent
TAIL = ("\n\n🔗 הקישור לחנות בביו של הפרופיל\n(החנות שלי כמפיץ מורשה של FOREVER)\nהתמונה להמחשה.\n\n"
        "#חנוכה #מתנה_לחנוכה #אלוורה #טיפוח #פוראוור #איכות_חיים")
today = (datetime.datetime.utcnow() + datetime.timedelta(hours=2)).date().isoformat()
state = post.load_state()
done = state.setdefault("ig_hanukkah", [])
for p in json.loads((D / "posts.json").read_text(encoding="utf-8")):
    if p["date"] != today or p["date"] in done:
        continue
    if not (D / p["img"]).exists():
        print("אין עדיין תמונה לפוסט של היום - מדלג"); continue
    url = f"{post.PUBLIC_BASE}/hanukkah_{p['img']}"
    c = post.graph_post(f"{post.IG_USER_ID}/media", {"image_url": url, "caption": p["caption"] + TAIL})
    for _ in range(30):
        if post.graph_get(c["id"], {"fields": "status_code"}).get("status_code") in ("FINISHED", "ERROR"):
            break
        post.time.sleep(5)
    r = post.graph_post(f"{post.IG_USER_ID}/media_publish", {"creation_id": c["id"]})
    done.append(p["date"]); post.save_state(state)
    print("פורסם באינסטגרם:", p["date"], r.get("id"))
