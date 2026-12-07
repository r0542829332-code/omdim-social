"""Bluesky: one short quote from "The Daughters of Dinah" per run (3 times a week), with a link card to the book page.
Uses the official AT Protocol API with an app password (BSKY_HANDLE + BSKY_APP_PASSWORD). Posts only to Ram's own account.
The queue (dinah/quotes.json) holds brief, non-graphic quotations chosen by the publisher; state is kept in state.json (bluesky_dinah)."""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parents[1])); import polite  # פניות מנומסות – ראו polite.py
import datetime, json, os, re, sys, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import post

H = os.environ.get("BSKY_HANDLE", "").strip()
PW = os.environ.get("BSKY_APP_PASSWORD", "").strip()
PDS = "https://bsky.social/xrpc/"
PAGE = "https://r0542829332-code.github.io/omdim-social/books/dinah/"
TAGS = ["#Holocaust", "#WomensHistory", "#Books"]


def call(method, body=None, token=None, raw=None, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(PDS + method, data=data, method="POST" if data is not None else "GET")
    if data is not None:
        req.add_header("Content-Type", ctype)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with polite.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Bluesky {method} failed: {e.code} {e.read().decode('utf-8', 'ignore')[:300]}")


def main():
    if not (H and PW):
        print("Missing:", ("BSKY_HANDLE " if not H else "") + ("BSKY_APP_PASSWORD" if not PW else "")); return
    quotes = json.loads((ROOT / "dinah" / "quotes.json").read_text(encoding="utf-8"))
    state = post.load_state()
    i = state.get("bluesky_dinah", 0)
    if i >= len(quotes):
        i = 0  # start the round again
    q = quotes[i]
    text = f"“{q['quote']}”\n\n— The Daughters of Dinah, {q['chapter']}"
    facets = []
    for t in TAGS:
        if len(text) + len(t) + 2 <= 295:
            text += ("\n\n" if t == TAGS[0] else " ") + t
            start = len(text.encode("utf-8")) - len(t.encode("utf-8"))
            facets.append({"index": {"byteStart": start, "byteEnd": start + len(t.encode("utf-8"))},
                           "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": t[1:]}]})
    H2 = H.lstrip("@").strip()
    if "." not in H2:
        H2 += ".bsky.social"  # handle written without the domain
    s = call("com.atproto.server.createSession", {"identifier": H2, "password": PW})
    tok, did = s["accessJwt"], s["did"]
    thumb = call("com.atproto.repo.uploadBlob", token=tok, raw=(ROOT / "dinah" / "thumb.jpg").read_bytes(), ctype="image/jpeg")["blob"]
    record = {"$type": "app.bsky.feed.post", "text": text, "facets": facets, "langs": ["en"],
              "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
              "embed": {"$type": "app.bsky.embed.external", "external": {
                  "uri": PAGE + "?utm_source=bluesky&utm_medium=social&utm_campaign=dinah", "title": "The Daughters of Dinah – The Hidden Face of the Holocaust",
                  "description": "A documentary narrative by Shlomit Rachamim Karo, based on twenty-one testimonies of Holocaust survivors.",
                  "thumb": thumb}}}
    r = call("com.atproto.repo.createRecord", {"repo": did, "collection": "app.bsky.feed.post", "record": record}, token=tok)
    print("Posted to Bluesky:", r.get("uri"), "|", q["chapter"])
    state["bluesky_dinah"] = i + 1
    post.save_state(state)


if __name__ == "__main__":
    main()
