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

PLACEHOLDER = re.compile(r"(\[STUDENT:[^\]]*\])")


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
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


def render_diagram_png(diagram):
    """PNG bytes for a {'nodes','edges'} diagram, or None if Graphviz is not installed."""
    exe = shutil.which("dot")
    if not exe:
        return None
    source = diagrams.dot(diagram["nodes"], diagram["edges"], "LR")
    try:
        done = subprocess.run([exe, "-Tpng", "-Gdpi=150"], input=source.encode("utf-8"), capture_output=True, timeout=30)
        return done.stdout if done.returncode == 0 and done.stdout else None
    except (OSError, subprocess.SubprocessError):
        return None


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


def paper_docx(paper, student, details):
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
                                       details.get("university")) if x) or "[STUDENT: department, college, university]",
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

    for n, sec in enumerate(paper["sections"]):
        h = doc.add_paragraph()
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h.paragraph_format.space_before = Pt(8)
        h.paragraph_format.keep_with_next = True
        run = h.add_run(f"{ROMAN[n] if n < len(ROMAN) else n + 1}. {sec['heading'].upper()}")
        run.font.size = Pt(10)
        for para in sec["paragraphs"]:
            justified(para)

    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h.paragraph_format.space_before = Pt(8)
    h.add_run("REFERENCES").font.size = Pt(10)
    refs = paper["references"] or ["[STUDENT: add your references here, in IEEE style.]"]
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
    for i, text in enumerate(header):
        cell = table.rows[0].cells[i]
        cell.text = ""
        add_text(cell.paragraphs[0], text, bold=True, size=11)
    for row in rows:
        cells = table.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            add_text(cells[i].paragraphs[0], str(text), size=11)
    if widths:
        for row in table.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Inches(w)
    return table


def _caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_text(p, text, bold=True, size=11)
    return p


def book_docx(book, student, details, plan, chosen_title, idea, guides=None):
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
    college = details.get("college") or "[STUDENT: college name]"
    dept = details.get("department") or "[STUDENT: department]"
    uni = details.get("university") or "[STUDENT: university]"
    year = details.get("academic_year") or "[STUDENT: academic year]"
    guide = details.get("guide_name") or "[STUDENT: guide name]"
    hod = details.get("hod_name") or "[STUDENT: HOD name]"
    principal = details.get("principal_name") or "[STUDENT: principal name]"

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
    _center(doc, "TABLE OF CONTENTS", size=size + 2, bold=True, space_after=12)
    _field(doc.add_paragraph(), 'TOC \\o "1-2" \\h \\z \\u')

    figures = _collect_figures(plan)
    _page_break(doc)
    _center(doc, "LIST OF FIGURES AND TABLES", size=size + 2, bold=True, space_after=12)
    for no, cap in figures["list"]:
        doc.add_paragraph(f"{no}  {cap}")

    # ---- main body: new section, arabic page numbers from 1
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    _page_number_format(body, "decimal", 1)

    for n, ch in enumerate(book["chapters"], 1):
        _heading(doc, f"CHAPTER {n}", 1, center=True, page_break=(n > 1))
        _center(doc, ch["title"], size=size + 4, bold=True, space_after=10, caps=True)
        for k, s in enumerate(ch["sections"], 1):
            _heading(doc, f"{n}.{k} {s['heading']}", 2)
            for para in s["paragraphs"]:
                _body(doc, para)
        if ch["title"] == "System Design":
            _design_extras(doc, plan, n, len(ch["sections"]) + 1, figures)

    # ---- references
    _heading(doc, "REFERENCES", 1, center=True, page_break=True)
    refs = book.get("references") or ["[STUDENT: add your references here, in IEEE style.]"]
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
        _heading(doc, f"A.{s['id']} {s['title']}", 2)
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
        _body(doc, "[STUDENT: replace the sample code below with the final program you actually used, if it differs.]")
        for s, g in codes:
            _heading(doc, f"B.{s['id']} Code for section {s['id']}: {s['title']}", 2)
            for f in g.get("files") or [{"filename": "", "code": g.get("code", ""), "explained": g.get("code_explained", [])}]:
                if f["filename"]:
                    _body(doc, f"File: {f['filename']}")
                _code_block(doc, f["code"])
                for e in f.get("explained", []):
                    _body(doc, f"{e['part']}: {e['meaning']}")


def _all_diagrams(plan):
    found = [{"title": "Block diagram of the proposed system", "kind": "blocks",
              "nodes": plan["blocks"], "edges": plan["links"]}]
    for d in plan.get("extra_diagrams") or []:
        found.append(d)
    return [d for d in found if d.get("nodes") and d.get("edges")]


def _collect_figures(plan):
    """Figure numbers are 3.x because the pictures sit in Chapter 3 (System Design)."""
    items = [("Table 3.1", "List of components and tools")]
    figs = _all_diagrams(plan)
    for i, d in enumerate(figs, 1):
        items.append((f"Figure 3.{i}", d["title"]))
    return {"list": items, "diagrams": figs}


def _design_extras(doc, plan, chapter_no, next_sub, figures):
    _heading(doc, f"{chapter_no}.{next_sub} Components and diagrams", 2)
    _caption(doc, "Table 3.1: List of components and tools")
    rows = [[m["item"], m["quantity"], m["purpose"], m["approx_cost_inr"]] for m in plan["materials"]]
    _table(doc, ["Component", "Qty", "Purpose", "Approx. cost (INR)"], rows, widths=[1.7, 0.5, 2.2, 0.9])
    for i, d in enumerate(figures["diagrams"], 1):
        doc.add_paragraph()
        png = render_diagram_png(d)
        if png:
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(io.BytesIO(png), width=Inches(5.0))
        else:
            _body(doc, "[STUDENT: draw this diagram and insert it here. Boxes: " +
                  ", ".join(n["label"] for n in d["nodes"]) + "]")
        _caption(doc, f"Figure 3.{i}: {d['title']}")
