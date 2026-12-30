#!/usr/bin/env python3
"""פוסט אחד בערוץ הטלגרם של רם על פרק 1 המצויר ביוטיוב (אישר רם 30.12.2026). לא מפרסם פעמיים."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite
import json, os, urllib.parse, urllib.request
from pathlib import Path
D = Path(__file__).resolve().parent
RES = D / "result.json"; res = json.loads(RES.read_text(encoding="utf-8"))
if res.get("telegram", {}).get("ok"):
    print("כבר פורסם"); raise SystemExit(0)
TEXT = ("סרט מצויר חדש: החותם האנושי, פרק 1, \"המלאכים החדשים\"\n"
        "חיפה, 2038. כל הקלטה וכל תצלום יכולים להשתנות בלי להשאיר סימן, וחנוך כותב במחברת נייר.\n"
        "לצפייה ביוטיוב: https://youtu.be/NhVhuFoLS4k\n"
        "הספר המלא בבוקפוד: https://bookpod.co.il/book/%D7%94%D7%97%D7%95%D7%AA%D7%9D-%D7%94%D7%90%D7%A0%D7%95%D7%A9%D7%99-38137")
tok = os.environ["TELEGRAM_BOT_TOKEN"].strip()
data = urllib.parse.urlencode({"chat_id": "@omdim_al_haraglayim", "text": TEXT}).encode()
try:
    with polite.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, timeout=30) as r:
        out = json.loads(r.read())
    res["telegram"] = {"ok": bool(out.get("ok")), "message_id": out.get("result", {}).get("message_id")}
except Exception as e:
    res["telegram"] = {"ok": False, "error": (e.read().decode()[:300] if hasattr(e, "read") else str(e)[:300])}
print(res["telegram"])
RES.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
