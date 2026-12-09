"""כתיבה יומית של הספר "זכות, לא בושה" עם Gemini (חוסך משאבי Claude) - רץ ב-GitHub Actions.

שלב 1: Gemini כותב את הפרק הבא לפי plan.md, עם חיפוש בגוגל (google_search) במקורות רשמיים.
שלב 2: Gemini בודק את הפרק שוב, טענה אחר טענה, מול מקורות רשמיים (בדיקת זכויות), ומתקן או מוחק כל מה שלא אומת.
שלב 3: מכניס את הפרק לפני "# אחרית דבר", מוסיף מקורות, מעדכן את יומן ההתקדמות, ושומר status.json.
אם משהו נכשל - לא משנה כלום (מחר ינסה שוב).
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite  # פניות מנומסות – ראו polite.py
import datetime, json, os, re, sys, time, urllib.request
from pathlib import Path

D = Path(__file__).parent
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
ERRORS = []  # שגיאות Gemini – נשמרות ב-zchut/last_error.txt כדי לבדוק למה הכתיבה נכשלה (8.12.2026)
# 8.12.2026: "gemini-flash-latest" הוא gemini-3.8-flash, ובחינם יש לו רק 20 בקשות ביום לכל הפרויקט,
# וכל הפעולות האחרות משתמשות בו. לכן הכתיבה מתחילה במודלים עם מכסה נפרדת משלהם.
MODELS = ["gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-flash-latest", "gemini-3.5-flash-lite", "gemini-flash-lite-latest"]
TODAY = (datetime.datetime.utcnow() + datetime.timedelta(hours=2)).date()


def gemini(prompt, search=True, json_out=False):
    cfg = {"temperature": 0.4}
    if json_out and not search:
        cfg["responseMimeType"] = "application/json"
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg}
    if search:
        body["tools"] = [{"google_search": {}}]
    data = json.dumps(body).encode()
    for model in MODELS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    data=data, headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
                with polite.urlopen(req, timeout=180) as r:
                    j = json.loads(r.read())
                cand = j["candidates"][0]
                text = "".join(p.get("text", "") for p in cand["content"]["parts"]).strip()
                srcs = [c["web"]["uri"] for c in cand.get("groundingMetadata", {}).get("groundingChunks", []) if "web" in c]
                if text:
                    return text, srcs
            except Exception as e:
                detail = e.read().decode("utf-8", "ignore")[:2000] if hasattr(e, "read") else ""
                print(f"Gemini ({model}, חיפוש={search}) ניסיון {attempt + 1} נכשל:", str(e)[:200], detail, flush=True)
                ERRORS.append(f"{model} חיפוש={search} ניסיון {attempt + 1}: {str(e)[:150]} {detail[:600]}")
                if search and getattr(e, "code", 0) == 429:
                    print("החיפוש בגוגל של Gemini חסום כרגע (מכסה) – עוברים לכתיבה בלי חיפוש", flush=True)
                    return None, []  # מכסת החיפוש משותפת לכל המודלים – לא מנסים את כולם (8.12.2026)
                if "exceeded your current quota" in detail or getattr(e, "code", 0) == 404:
                    break  # מכסה נגמרה – לא מנסים שוב את אותו מודל (שומרים על כללי השירות, 8.12.2026)
                time.sleep(20 * (attempt + 1))
    return None, []


NO_SEARCH = ("\n\nחשוב (אין חיפוש בגוגל בריצה הזו): אל תכתוב שום מספר, סכום, אחוז, מספר ימים, תאריך, טלפון או תנאי זכאות "
             "שלא מופיע כבר בספר עצמו (בתוכן העניינים ובפרק הקודם שלפניך) או שאינו ידוע ומבוסס היטב. "
             "במקום פרטים מדויקים כתוב בכלליות, והוסף: \"כדאי לבדוק את הפרטים המעודכנים מול העובד הסוציאלי או באתר כל זכות\".")

def main():
    if not KEY:
        sys.exit("אין GEMINI_API_KEY")
    if os.environ.get("DIAG") == "models":
        # רשימת המודלים הזמינים למפתח (לא נספר במכסת הכתיבה)
        req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": KEY})
        with polite.urlopen(req, timeout=60) as r:
            for m in json.loads(r.read()).get("models", []):
                if "generateContent" in m.get("supportedGenerationMethods", []):
                    print("מודל:", m["name"], flush=True)
        return
    plan = (D / "plan.md").read_text(encoding="utf-8")
    content = (D / "content.txt").read_text(encoding="utf-8")
    if "הסתיים" in plan.split("## יומן התקדמות")[-1]:
        print("הספר הושלם - אין מה לכתוב"); return
    if not os.environ.get("FORCE") and f"{TODAY.day}.{TODAY.month}.{TODAY.year}:" in plan.split("## יומן התקדמות")[-1]:
        print("כבר נכתב פרק היום"); return
    done = [int(n) for n in re.findall(r"^# פרק (\d+):", content, re.M)]
    nxt = max(done) + 1
    m = re.search(rf"^\d+\. (פרק {nxt}: .+)$", plan, re.M)
    if not m:
        print("אין פרק", nxt, "בתוכנית"); return
    target = m.group(1)
    rules = plan.split("## רשימת הפרקים")[0]
    prev = content[content.rfind("# פרק"):content.find("# אחרית דבר")][:6000]
    toc = "\n".join(l for l in content.splitlines() if l.startswith("# "))
    # סיפורים אמיתיים שרם שלח במייל (המשימה היומית של Claude שומרת אותם כאן). כל סיפור: "## סיפור N" ואחריו הטקסט של רם.
    inbox = D / "stories_inbox.md"
    used = json.loads((D / "stories_used.json").read_text(encoding="utf-8")) if (D / "stories_used.json").exists() else []
    stories = ""
    if inbox.exists():
        for block in re.split(r"^## ", inbox.read_text(encoding="utf-8"), flags=re.M)[1:]:
            sid = block.splitlines()[0].strip()
            if sid not in used:
                stories += f"[{sid}]\n{block.split(chr(10), 1)[-1].strip()}\n\n"

    # ---- שלב 1: כתיבה ----
    p1 = (f"אתה כותב פרק חדש בספר העברי \"זכות, לא בושה – המדריך הפשוט לסל שיקום\" מאת רם שמריהו מנשה.\n\n{rules}\n"
          f"תוכן העניינים עד עכשיו:\n{toc}\n\nכך נראה הפרק הקודם (לסגנון בלבד):\n{prev}\n\n"
          f"המשימה: כתוב את \"{target}\" – כ-1,800 עד 2,200 מילים.\n"
          "חפש בגוגל ובדוק כל עובדה רק באתרים רשמיים: gov.il, health.gov.il, me.health.gov.il, btl.gov.il, kolzchut.org.il, "
          "mevaker.gov.il, main.knesset.gov.il. אל תכתוב סכום, אחוז, מספר ימים או תנאי זכאות שלא מצאת במקור רשמי.\n"
          "סיפורים (ביקש רם 4.12.2026): שלב בפרק סיפור אחד להמחשה, בשם בדוי, עם הכותרת \"## סיפור להמחשה: ...\" ושורה אחרונה \"מה לומדים מזה:\". "
          "בלי פרטים על אנשים אמיתיים ובלי עובדות שלא נבדקו.\n"
          + (f"בנוסף, אלה סיפורים אמיתיים שרם עצמו כתב. אם אחד מהם מתאים לנושא הפרק, שלב אותו תחת \"## מהניסיון של רם\", "
             f"בגוף ראשון, נאמן לגמרי למה שרם כתב (מותר רק לתקן ניסוח ופיסוק, אסור להוסיף פרטים), וכתוב בסוף הפלט שורה \"@@סיפור: <המזהה>\".\n{stories}\n" if stories else "")
          + "פלט: רק טקסט הפרק בתחביר של הקובץ. שורה ראשונה בדיוק: \"# " + target.split(" – ")[0] + " – ...\" (כותרת קצרה). "
          "אחרי הפרק, שורה \"@@מקורות\" ואחריה רשימת המקורות שבהם השתמשת, כל אחד בשורה: \"- שם האתר: שם העמוד\".")
    draft, s1 = gemini(p1)
    searched = bool(draft)
    if not draft:
        draft, s1 = gemini(p1 + NO_SEARCH, search=False)
    if not draft and os.environ.get("DIAG"):
        # בדיקה: האם רק החיפוש בגוגל חסום, או כל Gemini
        t, _ = gemini("ענה במילה אחת: שלום", search=False)
        print("בדיקת אבחון – Gemini בלי חיפוש:", "עובד" if t else "גם הוא חסום", flush=True)
    if not draft or not draft.lstrip().startswith("# פרק"):
        sys.exit("הכתיבה נכשלה - לא משנה כלום")

    # ---- שלב 2: בדיקת זכויות ----
    p2 = ("אתה בודק עובדות קפדן לספר על זכויות בסל שיקום בישראל. לפניך פרק. "
          "עבור על כל טענה עובדתית (חוק, נוהל, זכאות, סכום, אחוז, מספר, גוף אחראי, טלפון, אתר) ובדוק אותה בחיפוש בגוגל "
          "מול מקור רשמי עדכני (gov.il, btl.gov.il, kolzchut.org.il, mevaker.gov.il, knesset).\n"
          "- טענה נכונה: השאר.\n- טענה שגויה: תקן לפי המקור.\n"
          "- טענה שלא הצלחת לאמת: מחק אותה, או נסח בכלליות והוסף \"כדאי לבדוק מול העובד הסוציאלי או באתר כל זכות\".\n"
          "אל תוסיף תוכן חדש, אל תשנה סגנון, ושמור על התחביר (#, ##, -, >, טבלאות, **). "
          "השאר את שורת \"@@מקורות\" והרשימה שאחריה, והוסף אליה מקורות שבדקת.\n"
          "פלט: קודם שורה אחת \"@@בדיקה: N טענות נבדקו, M תוקנו, K נמחקו\", ואחריה הפרק המתוקן המלא בלבד.\n\n" + draft)
    checked, s2 = gemini(p2) if searched else (None, [])
    if not checked:
        checked, s2 = gemini(p2.replace("ובדוק אותה בחיפוש בגוגל", "ובדוק אותה לפי הידע שלך") + NO_SEARCH
                             + "\nבלי חיפוש: מחק או הכלל כל פרט מדויק שאינך בטוח בו לגמרי.", search=False)
    if not checked or "# פרק" not in checked:
        sys.exit("בדיקת העובדות נכשלה - לא מפרסם פרק שלא נבדק")
    report = ""
    if checked.startswith("@@בדיקה"):
        report, checked = checked.split("\n", 1)
    checked = checked[checked.find("# פרק"):]
    used_sid = re.findall(r"@@סיפור:\s*(.+)", draft + "\n" + checked)
    checked = re.sub(r"^@@סיפור:.*$", "", checked, flags=re.M)
    chapter, _, srcs = checked.partition("@@מקורות")
    chapter = re.sub(r"\n{3,}", "\n\n", chapter.strip())
    if "> צעד קטן להיום" not in chapter:
        chapter += "\n\n> צעד קטן להיום: לכתוב שאלה אחת על הנושא הזה ולשאול אותה את העובד הסוציאלי או את רכז השיקום."
    words = len(chapter.split())
    if words < 900:
        sys.exit(f"הפרק קצר מדי ({words} מילים) - לא מפרסם")
    src_lines = [l.strip() for l in srcs.splitlines() if l.strip().startswith("- ")]

    # ---- שלב 3: שמירה ----
    i = content.find("# אחרית דבר")
    content = content[:i] + chapter + "\n\n" + content[i:]
    if src_lines:
        content = content.rstrip("\n") + "\n" + "\n".join(src_lines) + "\n"
    (D / "content.txt").write_text(content, encoding="utf-8")
    if used_sid:
        (D / "stories_used.json").write_text(json.dumps(used + [x.strip().strip("[]") for x in used_sid], ensure_ascii=False), encoding="utf-8")
    title = chapter.splitlines()[0][2:].strip()
    (D / "today.json").write_text(json.dumps({"date": TODAY.isoformat(), "title": title, "words": words,
                                                 "check": report.replace("@@בדיקה:", "").strip(),
                                                 "grounding": sorted(set(s1 + s2))[:30]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("נכתב:", title, "|", words, "מילים |", report, flush=True)


def log_pages():
    """אחרי make.py: מוסיף שורה ליומן ההתקדמות ושומר status.json."""
    t = json.loads((D / "today.json").read_text(encoding="utf-8"))
    pages = int(sys.argv[2])
    plan = (D / "plan.md").read_text(encoding="utf-8")
    line = f"- {TODAY.day}.{TODAY.month}.{TODAY.year}: {t['title']} נכתב (Gemini, עם בדיקת זכויות: {t['check'] or 'בוצעה'}). הספר עכשיו {pages} עמודים."
    if pages >= 232:
        line += " הסתיים."
    plan = plan.rstrip("\n") + "\n" + line + "\n"
    (D / "plan.md").write_text(plan, encoding="utf-8")
    (D / "status.json").write_text(json.dumps({"date": TODAY.isoformat(), "last_chapter": t["title"], "pages": pages,
                                                  "check": t["check"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("עמודים:", pages)


def run_main():
    err = D / "last_error.txt"
    try:
        main()
        err.unlink(missing_ok=True)
    except SystemExit as e:
        if e.code not in (None, 0):
            err.write_text(f"{TODAY}: {e.code}\n" + "\n".join(ERRORS[-6:]) + "\n", encoding="utf-8")
        raise
    except Exception:
        import traceback
        err.write_text(f"{TODAY}: שגיאה בקוד\n{traceback.format_exc()[-1500:]}\n" + "\n".join(ERRORS[-6:]) + "\n", encoding="utf-8")
        raise


if __name__ == "__main__":
    (log_pages if len(sys.argv) > 1 and sys.argv[1] == "log" else run_main)()
