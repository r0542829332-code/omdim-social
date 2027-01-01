"""נתונים שבועיים ויומיים (מ-1.1.2027 גם נתוני Muse ומכירות Forever, כל ערב) ללוח המחוונים (ביקש רם 7.12.2026): מכירות מהמייל, ספוטיפיי ורשתות שנקראות בדפדפן.
שימוש: python3 weekly_dash.py bookpod_sales_month=3 spotify_plays_total=120 ...
כותב ל-docs/dashboard/weekly.json (רק מספרים – בלי שמות קונים ובלי סכומי כסף).
"""
import datetime, json, sys
from pathlib import Path

OUT = Path(__file__).parent / "docs" / "dashboard" / "weekly.json"
NAMES = {  # מפתח: (שם בעברית, קבוצה)
    "bookpod_sales_week": ("ספרים שנמכרו בבוקפוד (השבוע)", "מכירות"),
    "bookpod_sales_month": ("ספרים שנמכרו בבוקפוד (החודש)", "מכירות"),
    "bookpod_sales_total": ("ספרים שנמכרו בבוקפוד (מאז תחילת הספירה)", "מכירות"),
    "forever_deals_week": ("עסקאות פוראוור (השבוע)", "מכירות"),
    "forever_deals_month": ("עסקאות פוראוור (החודש)", "מכירות"),
    "newsletter_subscribers": ("מנויים לניוזלטר", "רשתות"),
    "spotify_plays_total": ("האזנות בספוטיפיי (סך הכול)", "צפיות"),
    "spotify_followers": ("עוקבים בספוטיפיי", "רשתות"),
    "pinterest_followers": ("עוקבים בפינטרסט", "רשתות"),
    "pinterest_monthly_views": ("צפיות חודשיות בפינטרסט", "צפיות"),
    "tiktok_followers": ("עוקבים בטיקטוק", "רשתות"),
    "x_followers": ("עוקבים ב-X", "רשתות"),
    "muse_th_followers": ("עוקבים ב-Threads (מ-Muse)", "רשתות"),
    "muse_th_views_day": ("צפיות ב-Threads היום (מ-Muse)", "צפיות"),
    "muse_th_views_28d": ("צפיות ב-Threads ב-28 ימים (מ-Muse)", "צפיות"),
    "muse_fb_impressions_day": ("חשיפות בפייסבוק היום (מ-Muse)", "צפיות"),
    "muse_ig_views_day": ("צפיות באינסטגרם היום (מ-Muse)", "צפיות"),
    "linkedin_followers": ("עוקבים בלינקדאין", "רשתות"),
}


def main(args):
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"series": {}}
    today = (datetime.datetime.utcnow() + datetime.timedelta(hours=2)).date().isoformat()
    for a in args:
        k, _, v = a.partition("=")
        if k not in NAMES:
            print("מפתח לא מוכר, דילגתי:", k); continue
        try:
            v = float(v)
        except ValueError:
            print("ערך לא מספרי, דילגתי:", a); continue
        pts = [p for p in data["series"].get(k, []) if p[0] != today] + [[today, v]]
        data["series"][k] = sorted(pts)[-60:]
    data["names"] = {k: list(v) for k, v in NAMES.items()}
    data["updated"] = today
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    print("נשמר:", OUT)


if __name__ == "__main__":
    main(sys.argv[1:])
