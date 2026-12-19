"""מידע אחיד על כל ספרי השמע: שם, תיאור, קישור לבוקפוד ודף מתנה (10.12.2026).
משמש לעמודי הקטעים באתר, לפינים, ולהמלצה על ספר נוסף בסוף כל קטע."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOME = "https://r0542829332-code.github.io/omdim-social/"
STORE = "https://bookpod.co.il/author/%D7%A8%D7%9D-%D7%A9%D7%9E%D7%A8%D7%99%D7%94%D7%95-%D7%9E%D7%A0%D7%A9%D7%94"

BOOKS = {
    "omdim": {"name": "עומדים על הרגליים", "about": "תרגול עדין לשיווי משקל, יציבות והליכה בטוחה, בהשראת צ'יקונג וטאי צ'י.",
              "store": STORE, "gift": HOME + "subscribe/", "kind": "health"},
    "zchut": {"name": "זכות, לא בושה", "about": "המדריך הפשוט לזכויות בסל שיקום.",
              "store": STORE, "gift": HOME + "zchut/", "kind": "guide"},
    "refua": {"name": "רפואה בבית האדם", "about": "רפואה טבעית ואורח חיים בריא בבית: הרגלים, תזונה ותנועה.",
              "store": "https://bookpod.co.il/book/%D7%A8%D7%A4%D7%95%D7%90%D7%94-%D7%91%D7%91%D7%99%D7%AA-%D7%94%D7%90%D7%93%D7%9D-34565",
              "gift": HOME + "refua/", "kind": "health"},
}
for p in sorted((ROOT / "books").glob("*/book.json")):
    j = json.loads(p.read_text(encoding="utf-8"))
    BOOKS[p.parent.name] = {"name": j["title"], "about": j.get("about", ""), "store": j.get("url") or STORE,
                            "gift": HOME + p.parent.name + "/", "kind": j.get("kind", "")}

SHORT = {"omdim": "על שיווי משקל והליכה בטוחה.", "refua": "על רפואה טבעית ואורח חיים בריא בבית.",
         "nega": "מסע אישי אל שלום עם העור.", "mila": "על הכוח של מילים לשנות את הגוף והרגש.",
         "zchut": "המדריך הפשוט לזכויות בסל שיקום.", "pensia": "רומן על היום שבו כולם יצאו לפנסיה.",
         "chotam": "רומן על בינה מלאכותית ועל מה שהופך אותנו לבני אדם.",
         "omdim2": "תוכנית של 24 שבועות לתרגול יומי על כיסא."}

# המלצה הדדית: לכל ספר – ספר קרוב בנושא
NEXT = {"omdim": "refua", "refua": "nega", "nega": "mila", "mila": "omdim", "zchut": "omdim", "pensia": "chotam", "chotam": "pensia", "omdim2": "refua"}


def get(slug):
    return BOOKS.get(slug or "omdim", BOOKS["omdim"])


def recommend_sentence(slug):
    """משפט קצר להקראה בסוף קטע: המלצה על ספר נוסף."""
    nxt = NEXT.get(slug)
    if not nxt or nxt not in BOOKS:
        return ""
    b = BOOKS[nxt]
    return f"ואם אהבתם, נסו גם את ספר השמע \"{b['name']}\", {SHORT.get(nxt, '')} הוא מחכה לכם באותו פודקאסט.".replace(",  ", ". ")
