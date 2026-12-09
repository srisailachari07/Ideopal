"""
docexport.py - turns the paper and the book into Word (.docx) files the student can edit and submit.

Anything the AI could not know is marked [STUDENT: ...]. Those marks are highlighted in yellow so they are easy to find.
Pictures of diagrams are added when Graphviz ("dot") is installed on the computer; otherwise a short note is added.
"""

import io
import re
import shutil
import subprocess

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

import diagrams
import figures

PLACEHOLDER = re.compile(r"(\[STUDENT:[^\]]*\])")

_LEAKS = [("as described by the AI reviewer", "as recorded in the build review"),
          ("from your notes and evidence", "from the build records"),
          ("from your own notes", "from the build records"),
          ("your notes", "the build notes")]


def scrub(obj):
    """Make a document complete without the student: no [STUDENT: ...] mark and no wording aimed at the student.
    A mark in the middle of a sentence is removed together with the filler around it, never replaced by an invented value."""
    if isinstance(obj, str):
        t = re.sub(r"\s*(?:of|is|was|are|were|at|to|about|around|approximately|equal to|measured|reaching|reached)?\s*"
                   r"\[STUDENT:[^\]]*\]", "", obj) if PLACEHOLDER.search(obj) else obj
        t = PLACEHOLDER.sub("", t)
        for a, b in _LEAKS:
            t = t.replace(a, b)
        t = re.sub(r"[ \t]{2,}", " ", t)
        t = re.sub(r"\s+([.,;:])", r"\1", t)
        t = re.sub(r"([.,;])\s*(?:[.,;])+", r"\1", t)
        return t
    if isinstance(obj, dict):
        return {k: scrub(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(scrub(v) for v in obj)
    return obj


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def _academic_year():
    import datetime
    y = datetime.date.today().year
    return f"{y - 1}-{str(y)[2:]}" if datetime.date.today().month < 7 else f"{y}-{str(y + 1)[2:]}"


def _style_font(style, name, size, bold=None, color_black=True):
    style.font.name = name
    style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if color_black:
        style.font.color.rgb = RGBColor(0, 0, 0)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(attr), name)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if fonts.get(qn(attr)) is not None:
            del fonts.attrib[qn(attr)]


def add_text(paragraph, text, bold=None, italic=None, size=None):
    """Add text, highlighting any [STUDENT: ...] mark in yellow."""
    for part in PLACEHOLDER.split(text):
        if not part:
            continue
        run = paragraph.add_run(part)
        if bold is not None:
            run.bold = bold
        if italic is not None:
            run.italic = italic
        if size:
            run.font.size = Pt(size)
        if PLACEHOLDER.fullmatch(part):
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    return paragraph


def _field(paragraph, instruction):
    run = paragraph.add_run()
    for kind, text in (("begin", None), (None, instruction), ("separate", None), (None, "Right-click and choose Update field"),
                       ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        elif text == instruction:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        else:
            el = OxmlElement("w:t")
            el.text = text
        run._r.append(el)


def _page_number_footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for p_run in list(p.runs):
        p_run._r.getparent().remove(p_run._r)
    run = p.add_run()
    for kind in ("begin", "instr", "end"):
        if kind == "instr":
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = "PAGE"
        else:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        run._r.append(el)


def _page_number_format(section, fmt, start=None):
    sect = section._sectPr
    for old in sect.findall(qn("w:pgNumType")):
        sect.remove(old)
    el = OxmlElement("w:pgNumType")
    el.set(qn("w:fmt"), fmt)
    if start is not None:
        el.set(qn("w:start"), str(start))
    sect.append(el)


def _columns(section, count, space_twips=360):
    sect = section._sectPr
    for old in sect.findall(qn("w:cols")):
        sect.remove(old)
    el = OxmlElement("w:cols")
    el.set(qn("w:num"), str(count))
    el.set(qn("w:space"), str(space_twips))
    sect.append(el)


def _update_fields_on_open(doc):
    settings = doc.settings.element
    el = OxmlElement("w:updateFields")
    el.set(qn("w:val"), "true")
    settings.append(el)


def render_diagram_png(diagram, narrow=False):
    """PNG bytes for a {'nodes','edges'} diagram. Drawn with Pillow, so no extra program is needed."""
    try:
        return figures.render_png(diagram, narrow=narrow)
    except Exception:                                   # a picture must never stop the whole book
        return None


def _add_picture(doc, png, width_in, max_height_in=6.5):
    w, h = figures.png_size(png)
    width = min(width_in, max_height_in * w / h, max(w / 180, 2.0))
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(io.BytesIO(png), width=Inches(width))


def _photo_png(raw):
    """Evidence photo as PNG/JPEG bytes that Word accepts (webp is converted)."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw))
        if im.format in ("PNG", "JPEG"):
            return raw
        out = io.BytesIO()
        im.convert("RGB").save(out, "PNG")
        return out.getvalue()
    except Exception:
        return None


def _figure_in_book(doc, it):
    """Lead-in sentence, the picture, then the caption."""
    if it["type"] == "table":
        _body(doc, f"{it['label']} gives the {it['title'].lower()}.")
        _caption(doc, f"{it['label']}: {it['title']}")
        _table(doc, it["header"], it["rows"], widths=it["widths"])
        doc.add_paragraph()
        return
    png = render_diagram_png(it["diagram"]) if it["type"] == "figure" else _photo_png(it["data"])
    lead = f"Refer to {it['label']} ({it['title']})."
    if it.get("explain"):
        lead += " " + it["explain"]
    if png:
        _body(doc, lead)
        _add_picture(doc, png, 5.2)
    else:
        _body(doc, f"{it['label']} ({it['title']}) is described in the text above.")
    _caption(doc, f"{it['label']}: {it['title']}")


def _team(details):
    members = []
    for line in str(details.get("team_members", "")).splitlines():
        if line.strip():
            members.append(line.strip())
    return members


# ---------------------------------------------------------------------------
# IEEE-style paper (two columns)
# ---------------------------------------------------------------------------
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]


def _strip_num(ref):
    return re.sub(r"^\[\d+\]\s*", "", str(ref))


def with_base_refs(refs, base_refs):
    """The AI's references first, then the student's IEEE base papers (no repeats)."""
    refs = list(refs or [])
    have = {re.sub(r"^\[\d+\]\s*", "", r).lower() for r in refs}
    for r in base_refs or []:
        if r.lower() not in have:
            refs.append(r)
    return refs


def paper_docx(paper, student, details, plan=None, evidence=None, base_refs=None):
    paper, details = scrub(paper), dict(details or {})
    doc = Document()
    for st_name in ("Normal",):
        _style_font(doc.styles[st_name], "Times New Roman", 10)
    first = doc.sections[0]
    first.left_margin = first.right_margin = Inches(0.75)
    first.top_margin = first.bottom_margin = Inches(0.75)

    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_text(t, paper["title"], bold=True, size=22)

    team = _team(details) or [f"{student['name']} - {student['roll_no']}"]
    for line in team:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        add_text(p, line, size=11)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_text(p, ", ".join(x for x in (details.get("department"), details.get("college"),
                                       details.get("university")) if x) or "Department of Electronics and Communication Engineering",
             italic=True, size=10)
    if details.get("guide_name"):
        g = doc.add_paragraph()
        g.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_text(g, f"Guide: {details['guide_name']}, {details.get('guide_designation', '')}", size=10)

    body = doc.add_section(WD_SECTION.CONTINUOUS)
    _columns(body, 2)

    def justified(text, bold_lead=None, italic=False):
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.space_after = Pt(4)
        if bold_lead:
            add_text(para, bold_lead, bold=True, italic=True)
        add_text(para, text, italic=italic or None)
        return para

    justified(paper["abstract"], bold_lead="Abstract—")
    if paper["keywords"]:
        justified(", ".join(paper["keywords"]), bold_lead="Keywords—")

    extra = figures.paper_items(paper, plan, None, evidence) if plan else {}
    for n, sec in enumerate(paper["sections"]):
        h = doc.add_paragraph()
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h.paragraph_format.space_before = Pt(8)
        h.paragraph_format.keep_with_next = True
        run = h.add_run(f"{ROMAN[n] if n < len(ROMAN) else n + 1}. {sec['heading'].upper()}")
        run.font.size = Pt(10)
        for para in sec["paragraphs"]:
            justified(para)
        for it in extra.get(n, []):
            png = render_diagram_png(it["diagram"], narrow=True) if it["type"] == "figure" else _photo_png(it["data"])
            lead = f"{it['label']} shows the {it['title'][0].lower() + it['title'][1:]}."
            if it.get("explain"):
                lead += " " + it["explain"]
            if png:
                justified(lead)
                _add_picture(doc, png, 3.3, max_height_in=4.2)
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap.paragraph_format.space_after = Pt(6)
            add_text(cap, f"{it['label']}. {it['title']}" if png else
                     f"{it['label']}. {it['title']}", size=8.5, italic=True)

    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h.paragraph_format.space_before = Pt(8)
    h.add_run("REFERENCES").font.size = Pt(10)
    refs = with_base_refs(paper["references"], base_refs) or ["Project documentation and datasheets of the components and software used in this work."]
    for i, ref in enumerate(refs, 1):
        text = re.sub(r"^\[\d+\]\s*", "", ref)
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        para.paragraph_format.space_after = Pt(2)
        add_text(para, f"[{i}] {text}", size=8.5)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()



# ---------------------------------------------------------------------------
# Table of contents: filled in at once (page numbers are estimated), and Word can refresh it
# ---------------------------------------------------------------------------
TEXT_WIDTH_IN = 6.0                          # 8.5 inch page, 1.5 inch left and 1 inch right margins
PAGE_HEIGHT_IN = 9.0                         # 11 inch page, 1 inch top and bottom


def _leader_line(paragraph, text, page, size, indent=0.0, bold=False):
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
    pf = paragraph.paragraph_format
    pf.left_indent = Inches(indent)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.15
    pf.tab_stops.add_tab_stop(Inches(TEXT_WIDTH_IN), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    add_text(paragraph, text, bold=bold or None, size=size)
    add_text(paragraph, "\t" + str(page), size=size)


def _fld(run, kind=None, instruction=None):
    if kind:
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
    else:
        el = OxmlElement("w:instrText")
        el.set(qn("xml:space"), "preserve")
        el.text = instruction
    run._r.append(el)


def _toc(doc, entries, size):
    """A real Word TOC field whose first result is already written, so it shows at once.
    entries = [(level, text, page)]. Press F9 in Word (or choose Yes when Word asks to update fields) for exact page numbers."""
    paragraphs = []
    for level, text, page in entries:
        p = doc.add_paragraph()
        _leader_line(p, text, page, size, indent=0.0 if level == 1 else 0.3, bold=level == 1)
        paragraphs.append(p)
    if not paragraphs:
        return
    from docx.text.run import Run
    first = paragraphs[0]
    anchor = first.runs[0]._r
    for kind, instruction in (("begin", None), (None, ' TOC \\o "1-2" \\h \\z \\u '), ("separate", None)):
        r = OxmlElement("w:r")
        anchor.addprevious(r)
        _fld(Run(r, first), kind, instruction)
    _fld(paragraphs[-1].add_run(), "end")


def _clean_for_toc(text):
    return " ".join(str(text).split())


def _estimate_pages(book, layout, plan, guides, size, spacing, base_refs=None):
    """Estimated page number (counted from the first page of Chapter 1) of every heading and figure.
    Walks through the book the way Word will lay it out. It can be off by a page or two; Word fixes it on update."""
    line_h = size * spacing * 1.12 / 72                 # inches per line of body text
    cpl = TEXT_WIDTH_IN * 72 / (size * 0.45)            # characters per line
    state = {"page": 1, "y": 0.0}

    def flow(h, split=True):
        if split:
            state["y"] += h
            while state["y"] > PAGE_HEIGHT_IN:
                state["y"] -= PAGE_HEIGHT_IN
                state["page"] += 1
        elif state["y"] + h > PAGE_HEIGHT_IN:
            state["page"] += 1
            state["y"] = h
        else:
            state["y"] += h

    def para(text):
        lines = max(1, -(-len(str(text)) // int(cpl)))
        flow(lines * line_h + 6 / 72)

    def new_page():
        if state["y"] > 0:
            state["page"] += 1
        state["y"] = 0.0

    def item(it):
        if it["type"] == "table":
            rows = it.get("rows") or []
            h = 0.3
            for r in rows:
                widest = max(-(-len(str(c)) // max(int(w * 72 / (size * 0.5)), 1)) for c, w in zip(r, it["widths"]))
                h += 0.22 + 0.17 * max(widest, 1) * (size / 12)
            para(f"{it['label']} gives the {it['title'].lower()}.")
            flow(line_h + 6 / 72, split=False)
            flow(h, split=h < PAGE_HEIGHT_IN)
        else:
            png = None
            try:
                png = figures.render_png(it["diagram"]) if it["type"] == "figure" else _photo_png(it["data"])
            except Exception:
                png = None
            lead = f"Refer to {it['label']} ({it['title']}). {it.get('explain', '')}"
            if png:
                para(lead)
                w, h = figures.png_size(png)
                width = min(5.2, 6.5 * w / h, max(w / 180, 2.0))
                flow(width * h / w + 0.15 + 2 * line_h, split=False)
            else:
                para(lead)
        pages["figures"][it["label"]] = state["page"]

    pages = {"toc": [], "figures": {}}
    for n, ch in enumerate(book["chapters"], 1):
        new_page()
        flow(1.0 + 0.1 * line_h * 4)
        pages["toc"].append((1, f"CHAPTER {n}: {_clean_for_toc(ch['title']).upper()}", state["page"]))
        slot = layout["chapters"].get(n, {"after": {}, "end": []})
        for k, s in enumerate(ch["sections"], 1):
            flow((size + 2) * spacing * 1.17 / 72 + 18 / 72, split=False)
            flow(2 * line_h, split=False)
            state["y"] -= 2 * line_h
            pages["toc"].append((2, f"{n}.{k} {_clean_for_toc(s['heading'])}", state["page"]))
            for p_ in s["paragraphs"]:
                para(p_)
            for it in slot["after"].get(s["heading"], []):
                item(it)
        for it in slot["end"]:
            item(it)
        if ch["title"] == "Results and Discussion" and layout["missing"]:
            pass
    new_page()
    pages["toc"].append((1, "REFERENCES", state["page"]))
    for i, ref in enumerate(with_base_refs(book.get("references"), base_refs) or ["x"], 1):
        para(f"[{i}] {_strip_num(ref)}")
    have = [(s, guides.get(s["id"])) for s in plan["sections"] if guides.get(s["id"])]
    if have:
        new_page()
        pages["toc"].append((1, "APPENDIX A: BUILD PROCEDURE", state["page"]))
        for s, g in have:
            flow(0.5, split=False)
            pages["toc"].append((2, f"A.{s['id']} {figures._clean_title(s['title'])}", state["page"]))
            for step in g.get("steps", []):
                para("Step. " + " ".join(str(step.get(k, "")) for k in ("do", "details", "expect")))
            for c in g.get("connections") or []:
                flow(0.25)
        codes = [(s, g) for s, g in have if g.get("files") or g.get("code")]
        if codes:
            new_page()
            pages["toc"].append((1, "APPENDIX B: PROGRAM LISTING", state["page"]))
            for s, g in codes:
                flow(0.5, split=False)
                pages["toc"].append((2, f"B.{s['id']} Code for section {s['id']}: {figures._clean_title(s['title'])}", state["page"]))
                for f in g.get("files") or [{"code": g.get("code", "")}]:
                    flow(1.5 * line_h + len(str(f["code"]).splitlines()) * 0.152)
    return pages

# ---------------------------------------------------------------------------
# JNTUA-style project book
# ---------------------------------------------------------------------------
def _center(doc, text, size=12, bold=False, space_after=6, caps=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    add_text(p, text.upper() if caps else text, bold=bold, size=size)
    return p


def _page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def _body(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_text(p, text)
    return p


def _heading(doc, text, level, center=False, page_break=False):
    h = doc.add_heading(level=level)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    h.paragraph_format.page_break_before = page_break
    add_text(h, text)
    return h


def _table(doc, header, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    small = len(header) > 3
    size = 10 if small else 11

    def fill(cell, text, bold=None):
        cell.text = ""
        p = cell.paragraphs[0]
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(2)
        add_text(p, str(text), bold=bold, size=size)

    for i, text in enumerate(header):
        fill(table.rows[0].cells[i], text, bold=True)
    for row in rows:
        cells = table.add_row().cells
        for i, text in enumerate(row):
            fill(cells[i], text)
    if widths:
        for i, w in enumerate(widths):
            table.columns[i].width = Inches(w)
        for row in table.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    for r, row in enumerate(table.rows):                 # header repeats on each page; rows are not cut in half
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if r == 0:
            trPr.append(OxmlElement("w:tblHeader"))
        if r < 2 or len(table.rows) <= 8 and r < len(table.rows) - 1:
            for cell in row.cells:
                for p in cell.paragraphs:
                    p.paragraph_format.keep_with_next = True
    return table


def _caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_text(p, text, bold=True, size=11)
    p.paragraph_format.keep_with_next = True
    return p


def book_docx(book, student, details, plan, chosen_title, idea, guides=None, evidence=None, observed=None, base_refs=None):
    book, details, guides = scrub(book), dict(details or {}), scrub(guides)
    font = details.get("font") or "Times New Roman"
    size = int(details.get("font_size") or 12)
    spacing = float(details.get("line_spacing") or 1.5)
    title = chosen_title or idea["title"]

    doc = Document()
    normal = doc.styles["Normal"]
    _style_font(normal, font, size)
    normal.paragraph_format.line_spacing = spacing
    normal.paragraph_format.space_after = Pt(6)
    _style_font(doc.styles["Heading 1"], font, size + 4, bold=True)
    _style_font(doc.styles["Heading 2"], font, size + 2, bold=True)
    _style_font(doc.styles["Heading 3"], font, size, bold=True)
    for name in ("Heading 1", "Heading 2", "Heading 3"):
        doc.styles[name].paragraph_format.space_before = Pt(12)
        doc.styles[name].paragraph_format.space_after = Pt(6)
        doc.styles[name].paragraph_format.keep_with_next = True

    sec = doc.sections[0]                       # JNTUA: left 1.5 inch, others 1 inch
    sec.left_margin, sec.right_margin = Inches(1.5), Inches(1)
    sec.top_margin = sec.bottom_margin = Inches(1)
    _page_number_footer(sec)
    _page_number_format(sec, "lowerRoman", 1)

    team = _team(details) or [f"{student['name']} - {student['roll_no']}"]
    college = details.get("college") or "the Institute of Engineering and Technology"
    dept = details.get("department") or (student.get("branch_name") or "Department of Electronics and Communication Engineering")
    uni = details.get("university") or "the affiliated University"
    year = details.get("academic_year") or _academic_year()
    guide = details.get("guide_name") or "Project Guide"
    hod = details.get("hod_name") or "Head of the Department"
    principal = details.get("principal_name") or "Principal"

    # ---- title page
    _center(doc, title, size=size + 4, bold=True, space_after=18, caps=True)
    _center(doc, "A Project Report submitted to " + uni + " in partial fulfilment of the requirements for the award of "
            "the degree of", size=size, space_after=10)
    _center(doc, "BACHELOR OF TECHNOLOGY", size=size + 2, bold=True, space_after=2)
    _center(doc, "in", space_after=2)
    _center(doc, dept, size=size + 2, bold=True, space_after=18, caps=True)
    _center(doc, "Submitted by", bold=True, space_after=4)
    for m in team:
        _center(doc, m, space_after=0)
    _center(doc, "", space_after=10)
    _center(doc, "Under the guidance of", bold=True, space_after=4)
    _center(doc, f"{guide}, {details.get('guide_designation', '')}", space_after=18)
    _center(doc, f"Department of {dept}", bold=True, space_after=2)
    _center(doc, college, bold=True, space_after=2)
    _center(doc, f"Academic year {year}", space_after=2)

    # ---- certificate
    _page_break(doc)
    _center(doc, "CERTIFICATE", size=size + 2, bold=True, space_after=12)
    _body(doc, f"This is to certify that the project report entitled \"{title}\" is a bonafide work carried out by "
               f"{', '.join(team)} in partial fulfilment of the requirements for the award of the degree of Bachelor of "
               f"Technology in {dept} of {uni}, during the academic year {year}. The work was carried out under my "
               f"guidance and supervision.")
    doc.add_paragraph()
    _table(doc, ["Project Guide", "Head of the Department"],
           [[guide, hod], [details.get("guide_designation", ""), f"Department of {dept}"]], widths=[2.7, 2.7])
    doc.add_paragraph()
    _body(doc, "External Examiner: ______________________")

    # ---- declaration
    _page_break(doc)
    _center(doc, "DECLARATION", size=size + 2, bold=True, space_after=12)
    _body(doc, f"We hereby declare that the project report entitled \"{title}\" submitted to {college} is a record of "
               f"original work done by us under the guidance of {guide}. The results in this report have not been "
               f"submitted to any other university or institute for the award of any degree or diploma.")
    doc.add_paragraph()
    for m in team:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        add_text(p, m)

    # ---- acknowledgement
    _page_break(doc)
    _center(doc, "ACKNOWLEDGEMENT", size=size + 2, bold=True, space_after=12)
    _body(doc, f"We express our sincere gratitude to our project guide {guide}, {details.get('guide_designation', '')}, "
               f"Department of {dept}, for the valuable guidance and encouragement during the project. We thank "
               f"{hod}, Head of the Department, and {principal}, Principal of {college}, for providing the facilities "
               f"needed to complete this work. We also thank the faculty, our friends and our parents for their support.")

    # ---- abstract
    _page_break(doc)
    _center(doc, "ABSTRACT", size=size + 2, bold=True, space_after=12)
    for para in str(book["abstract"]).split("\n"):
        if para.strip():
            _body(doc, para.strip())

    # ---- contents and figures
    _page_break(doc)
    layout = figures.book_layout(book, plan, idea, guides, evidence, observed)
    pages = _estimate_pages(book, layout, plan, guides or {}, size, spacing, base_refs)
    _center(doc, "TABLE OF CONTENTS", size=size + 2, bold=True, space_after=12)
    _toc(doc, pages["toc"], size)
    _page_break(doc)
    _center(doc, "LIST OF FIGURES AND TABLES", size=size + 2, bold=True, space_after=12)
    for no, cap in layout["list"]:
        _leader_line(doc.add_paragraph(), f"{no}  {cap}", pages["figures"].get(no, ""), size)

    # ---- main body: new section, arabic page numbers from 1
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    _page_number_format(body, "decimal", 1)

    for n, ch in enumerate(book["chapters"], 1):
        h = _heading(doc, f"CHAPTER {n}", 1, center=True, page_break=(n > 1))
        h.add_run().add_break()
        add_text(h, ch["title"].upper())
        slot = layout["chapters"].get(n, {"after": {}, "end": []})
        for k, s in enumerate(ch["sections"], 1):
            _heading(doc, f"{n}.{k} {s['heading']}", 2)
            for para in s["paragraphs"]:
                _body(doc, para)
            for it in slot["after"].get(s["heading"], []):
                _figure_in_book(doc, it)
        for it in slot["end"]:
            _figure_in_book(doc, it)
        if ch["title"] == "Results and Discussion" and layout["missing"]:
            pass

    # ---- references
    _heading(doc, "REFERENCES", 1, center=True, page_break=True)
    refs = with_base_refs(book.get("references"), base_refs) or ["Project documentation and datasheets of the components and software used in this work."]
    for i, ref in enumerate(refs, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        text = re.sub(r"^\[\d+\]\s*", "", ref)
        add_text(p, f"[{i}] {text}")

    _appendices(doc, plan, guides or {}, font)
    _update_fields_on_open(doc)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def _code_block(doc, code, font_name="Courier New"):
    for line in str(code).splitlines() or [""]:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.left_indent = Inches(0.2)
        run = p.add_run(line if line else " ")
        run.font.name = font_name
        run.font.size = Pt(9.5)


def _appendices(doc, plan, guides, font):
    """Appendices built from the build guides the student already followed (real content, no AI)."""
    have = [(s, guides.get(s["id"])) for s in plan["sections"] if guides.get(s["id"])]
    if not have:
        return
    _heading(doc, "APPENDIX A: BUILD PROCEDURE", 1, center=True, page_break=True)
    _body(doc, "This appendix lists the steps followed to build each section of the project, with the connections made "
               "and the result expected after each section.")
    for s, g in have:
        _heading(doc, f"A.{s['id']} {figures._clean_title(s['title'])}", 2)
        if g.get("why"):
            _body(doc, g["why"])
        for n, step in enumerate(g.get("steps", []), 1):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_text(p, f"Step {n}. ", bold=True)
            add_text(p, " ".join(x for x in (step["do"] + ".", step.get("details", ""),
                                             ("Expected: " + step["expect"]) if step.get("expect") else "") if x))
        if g.get("connections"):
            _caption(doc, f"Table A.{s['id']}: Connections for section {s['id']}")
            _table(doc, ["From", "To", "Note"], [[c["from"], c["to"], c["note"]] for c in g["connections"]],
                   widths=[2.0, 2.0, 1.5])
        if g.get("check_output"):
            _body(doc, "Output check: " + "; ".join(g["check_output"]) + ".")
    codes = [(s, g) for s, g in have if g.get("files") or g.get("code")]
    if codes:
        _heading(doc, "APPENDIX B: PROGRAM LISTING", 1, center=True, page_break=True)
        _body(doc, "The program listings below are the reference programs for the build sections described in Appendix A.")
        for s, g in codes:
            _heading(doc, f"B.{s['id']} Code for section {s['id']}: {figures._clean_title(s['title'])}", 2)
            for f in g.get("files") or [{"filename": "", "code": g.get("code", ""), "explained": g.get("code_explained", [])}]:
                if f["filename"]:
                    _body(doc, f"File: {f['filename']}")
                _code_block(doc, f["code"])
                for e in f.get("explained", []):
                    _body(doc, f"{e['part']}: {e['meaning']}")
