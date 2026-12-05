"""סימון קישורים לפי ערוץ, כדי שב-Google Analytics יופיע מאיזו רשת הגיע כל מבקר.
תג utm_source = שם הרשת, utm_medium = social, utm_campaign = סוג הפרסום."""
from urllib.parse import urlsplit, urlunsplit


def tag(url, source, campaign="auto"):
    if "github.io/omdim-social" not in url:  # מסמנים רק קישורים לאתר שלנו
        return url
    s = urlsplit(url)
    q = (s.query + "&" if s.query else "") + f"utm_source={source}&utm_medium=social&utm_campaign={campaign}"
    return urlunsplit((s.scheme, s.netloc, s.path, q, s.fragment))
