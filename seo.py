"""ביטויי חיפוש לכל ספר, לכותרות ביוטיוב (ביקש רם 10.12.2026: רק 55 צפיות הגיעו מחיפוש).
הביטויים מתארים בדיוק את תוכן הספר – בלי הבטחות רפואיות ובלי מילות מפתח מטעות (כללי יוטיוב)."""
TOPICS = (
    ("עומדים על הרגליים", "תרגילי שיווי משקל ומניעת נפילות"),
    ("זכות, לא בושה", "מדריך לזכויות בסל שיקום"),
    ("רפואה בבית האדם", "רפואה טבעית ואורח חיים בריא"),
    ("נגע בעור", "טיפול טבעי בעור ובפסוריאזיס"),
    ("מילה שבונה", "NLP ותנ\"ך – כוחן של מילים"),
    ("היום שבו כולם יצאו לפנסיה", "רומן ישראלי – ספר שמע"),
)


def topic_for(text):
    for key, topic in TOPICS:
        if key in text:
            return topic
    return None


def seo_title(title, book, shorts=True, full=False):
    """כותרת: '<נושא הפרק> | <ביטוי חיפוש> | <ספר> #Shorts', עד 100 תווים (מגבלת יוטיוב)."""
    topic = topic_for(book) or topic_for(title)
    tail = " – ספר שמע מלא" if full else (" #Shorts" if shorts else "")
    for parts in ((title, topic, book), (title, topic), (title, book)):
        t = " | ".join(p for p in parts if p) + tail
        if len(t) <= 100:
            return t
    return (title[:100 - len(tail) - 3] + "…" + tail)[:100]
