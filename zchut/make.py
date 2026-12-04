"""בונה את הספר מ-content.txt: TOC עם מספרי עמודים אמיתיים, ועמודים עד כפולה של 4.
שימוש: python3 make.py   (בתיקייה עם content.txt, build.py, uno_upd.py)
פלט: book.docx, book.pdf
"""
import os, re, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__)); os.chdir(D)
fonts = os.path.expanduser("~/.fonts"); os.makedirs(fonts, exist_ok=True)
for f in ("DavidLibre-Regular", "DavidLibre-Bold"):
    p = f"{fonts}/{f}.ttf"
    if not os.path.exists(p):
        subprocess.run(["curl", "-sfL", "-o", p, f"https://raw.githubusercontent.com/google/fonts/main/ofl/davidlibre/{f}.ttf"])
subprocess.run(["fc-cache", "-f"], capture_output=True)
titles = [l[2:].strip() for l in open("content.txt", encoding="utf-8") if l.startswith("# ")]
def write_toc(pages): open("toc.txt", "w", encoding="utf-8").write("\n".join(f"{t}\t{p}" for t, p in zip(titles, pages)))
def pdf_pages(pdf): return int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
def build(pad):
    subprocess.run([sys.executable, "build.py", "content.txt", "book.docx", str(pad)], check=True)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "book.docx"], capture_output=True)
    return pdf_pages("book.pdf")
def heading_pages():
    n = pdf_pages("book.pdf"); res = {}; norm = lambda s: re.sub(r"[\W_]+", "", s)
    keys = {t: norm(t)[:14] for t in titles}
    for pg in range(4, n + 1):
        txt = subprocess.run(["pdftotext", "-f", str(pg), "-l", str(pg), "book.pdf", "-"], capture_output=True, text=True).stdout
        head = norm(re.sub(r"[‎‏‪-‮]", "", " ".join(txt.splitlines()[:3])))
        for t, k in keys.items():
            if t not in res and k and k in head: res[t] = pg
    return [res.get(t, 0) for t in titles]
write_toc(["0"] * len(titles)); build(0)
for _ in range(2):
    write_toc(heading_pages()); n = build(0)
pad = (4 - n % 4) % 4
n = build(pad) if pad else n
write_toc(heading_pages()); n = build(pad)
miss = [t for t, p in zip(titles, heading_pages()) if not p]
print("PAGES", n, "PAD", pad, "MISSING_TOC", miss)
