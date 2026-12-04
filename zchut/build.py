import re, sys
from docx import Document
from docx.shared import Pt, Mm, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

FONT = "David Libre"
src = open(sys.argv[1], encoding="utf-8").read().splitlines()
out = sys.argv[2]

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Mm(148), Mm(210)
for a in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
    setattr(sec, a, Mm(20))
sec.gutter = Mm(7.5)
sec.footer_distance = Mm(10)
sectPr = sec._sectPr
b = OxmlElement("w:bidi"); sectPr.append(b)

def set_style_font(style, size, bold=False, color=None):
    style.font.name = FONT; style.font.size = Pt(size); style.font.bold = bold
    if color: style.font.color.rgb = RGBColor.from_string(color)
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.append(rf)
    for k in ("ascii", "hAnsi", "cs", "eastAsia"):
        rf.set(qn("w:" + k), FONT)
    for tag, val in (("w:szCs", str(int(size * 2))),):
        e = OxmlElement(tag); e.set(qn("w:val"), val); rpr.append(e)
    if bold:
        rpr.append(OxmlElement("w:bCs"))
    rpr.append(OxmlElement("w:rtl"))

set_style_font(doc.styles["Normal"], 12)
doc.styles["Normal"].paragraph_format.space_after = Pt(6)
doc.styles["Normal"].paragraph_format.line_spacing = 1.2
set_style_font(doc.styles["Heading 1"], 20, True, "1F4E79")
set_style_font(doc.styles["Heading 2"], 14.5, True, "2E75B6")
for h in ("Heading 1", "Heading 2"):
    pf = doc.styles[h].paragraph_format
    pf.space_before = Pt(14 if h == "Heading 2" else 0); pf.space_after = Pt(8); pf.keep_with_next = True

def rtl_para(p):
    pPr = p._p.get_or_add_pPr()
    for old in pPr.findall(qn("w:jc")):
        pPr.remove(old)
    if pPr.find(qn("w:bidi")) is None:
        bd = OxmlElement("w:bidi"); bd.set(qn("w:val"), "1"); pPr.insert(0, bd)
    rpr = pPr.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr"); pPr.append(rpr)
    rpr.append(OxmlElement("w:rtl"))

def add_runs(p, text, bold=False, size=None, color=None):
    parts = re.split(r"(\*\*[^*]+\*\*)", text)
    for part in parts:
        if not part: continue
        isb = part.startswith("**")
        r = p.add_run(part[2:-2] if isb else part)
        r.font.name = FONT
        r.bold = bold or isb
        if size: r.font.size = Pt(size)
        if color: r.font.color.rgb = RGBColor.from_string(color)
        rpr = r._r.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts"); rpr.insert(0, rf)
        rf.set(qn("w:cs"), FONT)
        if r.bold: rpr.append(OxmlElement("w:bCs"))
        if size:
            e = OxmlElement("w:szCs"); e.set(qn("w:val"), str(int(size * 2))); rpr.append(e)
        rpr.append(OxmlElement("w:rtl"))

def para(text="", style=None, bold=False, size=None, color=None, page_break=False):
    p = doc.add_paragraph(style=style)
    if page_break: p.paragraph_format.page_break_before = True
    add_runs(p, text, bold, size, color)
    rtl_para(p)
    return p

def shade(p, fill="EAF3FB"):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    bdr = OxmlElement("w:pBdr")
    for side in ("right",):
        e = OxmlElement("w:" + side); e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "18"); e.set(qn("w:space"), "6"); e.set(qn("w:color"), "2E75B6"); bdr.append(e)
    pPr.append(bdr); pPr.append(shd)

def field(p, instr):
    for kind, txt in (("begin", None), (None, instr), ("separate", None), (None, ""), ("end", None)):
        r = p.add_run()
        if kind:
            fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), kind)
            if kind == "begin": fc.set(qn("w:dirty"), "true")
            r._r.append(fc)
        elif txt:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = txt; r._r.append(it)

# --- title page
for _ in range(5): para("")
para("זכות, לא בושה", bold=True, size=30, color="1F4E79")
para("המדריך הפשוט לסל שיקום", bold=True, size=17, color="2E75B6")
para("שיקום טוב מתחיל בסל שיקום", size=14)
for _ in range(6): para("")
para("רם שמריהו מנשה", bold=True, size=15)
para("אתגר שימוש סל שיקום", size=12)

# --- colophon
para("זכות, לא בושה – המדריך הפשוט לסל שיקום", bold=True, page_break=True)
for line in ["כותב: רם שמריהו מנשה", "הוצאה לאור: רם שמריהו מנשה", "בית הדפוס: בוקפוד", "מהדורה ראשונה, 2026", "",
             "© כל הזכויות שמורות לרם שמריהו מנשה.", "אין להעתיק, לשכפל, לצלם, להקליט או לשדר חלק כלשהו מספר זה בלי אישור בכתב מהכותב.", "",
             "הספר נותן מידע והכוונה כלליים בלבד, ואינו מחליף ייעוץ רפואי, משפטי או מקצועי. המידע נכון למועד הכתיבה, והנהלים עשויים להשתנות.", "",
             "במצב חירום נפשי: ער\"ן 1201, או מד\"א 101."]:
    para(line, size=10.5)

# --- TOC
para("תוכן העניינים", bold=True, size=20, color="1F4E79", page_break=True)
toc=[l.split("\t") for l in open("toc.txt",encoding="utf-8").read().splitlines()]
TW=5200
for k,(title,pg) in enumerate(toc):
    tp=doc.add_paragraph()
    pPr=tp._p.get_or_add_pPr(); tabs=OxmlElement("w:tabs"); tb=OxmlElement("w:tab")
    tb.set(qn("w:val"),"left"); tb.set(qn("w:leader"),"dot"); tb.set(qn("w:pos"),str(TW)); tabs.append(tb); pPr.append(tabs)
    tp.paragraph_format.space_after=Pt(4)
    if k==0:
        for kind,txt in (("begin",None),(None,' TOC \\o "1-1" \\h \\z \\u '),("separate",None)):
            r=tp.add_run()
            if kind:
                fc=OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"),kind); r._r.append(fc)
            else:
                it=OxmlElement("w:instrText"); it.set(qn("xml:space"),"preserve"); it.text=txt; r._r.append(it)
    add_runs(tp,title); r=tp.add_run(); r._r.append(OxmlElement("w:tab")); add_runs(tp,pg)
    if k==len(toc)-1:
        r=tp.add_run(); fc=OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"),"end"); r._r.append(fc)
    rtl_para(tp)

# --- body
i = 0
while i < len(src):
    line = src[i].rstrip()
    if not line.strip():
        i += 1; continue
    if line.startswith("# "):
        para(line[2:], style="Heading 1", page_break=True)
    elif line.startswith("## "):
        para(line[3:], style="Heading 2")
    elif line.startswith("> "):
        q = para(line[2:], bold=True, color="1F4E79"); shade(q)
        q.paragraph_format.space_before = Pt(8); q.paragraph_format.space_after = Pt(10)
    elif line.startswith("- "):
        q = para("•  " + line[2:])
        q.paragraph_format.right_indent = Mm(4); q.paragraph_format.first_line_indent = Mm(-4)
        q.paragraph_format.space_after = Pt(3)
    elif re.match(r"^\d+\. ", line):
        q = para(line)
        q.paragraph_format.right_indent = Mm(5); q.paragraph_format.first_line_indent = Mm(-5)
        q.paragraph_format.space_after = Pt(3)
    elif line.startswith("|"):
        rows = []
        while i < len(src) and src[i].startswith("|"):
            rows.append([c.strip() for c in src[i].strip().strip("|").split("|")]); i += 1
        t = doc.add_table(rows=len(rows), cols=len(rows[0])); t.style = "Table Grid"
        tblPr = t._tbl.tblPr; bv = OxmlElement("w:bidiVisual"); tblPr.append(bv)
        for ri, row in enumerate(rows):
            for ci, txt in enumerate(row):
                cell = t.cell(ri, ci); cp = cell.paragraphs[0]
                add_runs(cp, txt, bold=(ri == 0), size=10.5, color="FFFFFF" if ri == 0 else None); rtl_para(cp)
                cp.paragraph_format.space_after = Pt(2)
                if ri == 0:
                    tcPr = cell._tc.get_or_add_tcPr(); s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:fill"), "2E75B6"); tcPr.append(s)
        para("")
        continue
    else:
        para(line)
    i += 1

PAD=int(sys.argv[3]) if len(sys.argv)>3 else 0
for k in range(PAD):
    para("הערות" if k==0 else "עמוד זה הושאר ריק במתכוון", bold=(k==0), size=(16 if k==0 else 10), color=("1F4E79" if k==0 else "808080"), page_break=True)
    if k==0:
        for _ in range(12): para("_____________________________________________", color="BFBFBF")
# --- footer page numbers
fp = sec.footer.paragraphs[0]; field(fp, "PAGE"); rtl_para(fp)
for r in fp.runs: r.font.name = FONT; r.font.size = Pt(10)

# update fields on open
doc.save(out)
print("saved", out)
