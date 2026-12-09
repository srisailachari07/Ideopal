"""projectpdf.py - the project brief PDF: problem statement, proposed statement, software, abstract and the IEEE base papers."""
import io
from datetime import date
from xml.sax.saxutils import escape

import categories
from ideapdf import INK, SLATE, TEAL, _bullets, _styles
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NOT_YET = "Not written yet. Open My projects, press the button for this part, then download the PDF again."


def _t(text):
    """Text safe for the built-in PDF fonts: unusual characters become plain ones, so no black boxes."""
    text = str(text or "")
    for a, b in {"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "•": "-",
                 "−": "-", " ": " ", "→": "->", "µ": "u", "μ": "u", "≤": "<=", "≥": ">="}.items():
        text = text.replace(a, b)
    return text.encode("latin-1", "replace").decode("latin-1")


def _p(text, style):
    return Paragraph(escape(_t(text)), style)


def _link(url, label=None):
    return f'<link href="{escape(url, {chr(34): "&quot;"})}" color="#1F5FBF"><u>{escape(_t(label or url))}</u></link>'


def software_list(idea, plan=None):
    items = list((plan or {}).get("software_tools") or []) or list(idea.get("software_needed") or [])
    stack = [str(t) for t in ((plan or {}).get("tech_stack") or idea.get("tech_stack") or [])]
    out = []
    for x in items + stack:
        if str(x).strip() and str(x).strip().lower() not in {o.lower() for o in out}:
            out.append(str(x).strip())
    return out


def _paper_block(n, p, st):
    cell = ParagraphStyle("c", parent=st["body"], fontSize=9, leading=12)
    lab = ParagraphStyle("lab", parent=cell, fontName="Helvetica-Bold", textColor=INK)
    authors = ", ".join(p.get("authors") or []) or "Not listed in the index"
    affs = "; ".join(p.get("affiliations") or []) or "Not listed in the index. See the first page of the paper."
    venue = _t(p.get("venue") or "IEEE")
    details = [f"vol. {p['volume']}" if p.get("volume") else "", f"no. {p['issue']}" if p.get("issue") else "",
               f"pp. {p['pages']}" if p.get("pages") else "", str(p["year"]) if p.get("year") else ""]
    venue_line = ", ".join([venue] + [d for d in details if d])
    kind = "IEEE journal" if "journal" in (p.get("type") or "") else "IEEE conference" if "proceedings" in (p.get("type") or "") else "IEEE"
    links = f"IEEE DOI: {_link(p['url'])}<br/>Semantic Scholar: {_link(p.get('s2_url') or p['url'])}"
    rows = [("Paper title", _t(p["title"])), ("Authors and affiliations", f"{escape(_t(authors))}<br/><i>{escape(_t(affs))}</i>"),
            ("Publication venue", f"{kind}: {venue_line}"), ("Clickable links", links),
            ("Core problem addressed", _t(p.get("problem", ""))), ("Methodology", _t(p.get("method", ""))),
            ("Key quantitative results", _t(p.get("results", "")))]
    data = [[Paragraph(escape(a), lab), Paragraph(b if a in ("Clickable links", "Authors and affiliations") else escape(b), cell)]
            for a, b in rows]
    table = Table(data, colWidths=[38 * mm, 132 * mm])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C9D2DF")),
                               ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF4F6")),
                               ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]))
    return [Paragraph(escape(f"Base paper {n}"), st["h"]), table, Spacer(1, 6)]


def project_pdf(student, idea, branch, domain, brief=None, papers=None, plan=None):
    """brief: from problem.py; papers: {"papers": [...], "synthesis": "..."} from basepapers.py. Parts not written yet say so."""
    st = _styles()
    brief = brief or {}
    papers = papers or {}
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                            title=_t(idea.get("title", "Project brief")), author="Ideopal")
    story = [Paragraph("Project brief", st["sub"]), _p(idea.get("title", ""), st["title"]),
             _p(f"{branch}, {domain}  |  {categories.tag_line(idea)}", st["tag"]),
             _p(f"Prepared for {student['name']} ({student['roll_no']})  |  {date.today():%d %b %Y}", st["sub"]),
             HRFlowable(width="100%", color=TEAL, thickness=1)]

    def section(title, text, bullets=None):
        story.append(KeepTogether([_p(title, st["h"])]))
        story.append(_p(text or NOT_YET, st["body"]))
        if bullets:
            story.append(_bullets([_t(b) for b in bullets], st["body"]))

    section("1. Problem statement", brief.get("statement"))
    section("2. Proposed statement", brief.get("proposed"))
    if brief.get("objectives"):
        story.append(_p("Objectives", st["label"]))
        story.append(_bullets([_t(o) for o in brief["objectives"]], st["body"]))
    if brief.get("scope"):
        story.append(_p("Scope: " + brief["scope"], st["body"]))
    story.append(_p("3. Software and tools used", st["h"]))
    sw = software_list(idea, plan)
    story.append(_bullets([_t(x) for x in sw], st["body"]) if sw else _p("Not specified yet.", st["body"]))
    section("4. Abstract", brief.get("abstract"))

    story.append(_p("5. IEEE base papers", st["h"]))
    rows = papers.get("papers") or []
    if rows:
        story.append(_p("These papers come from the Crossref index of IEEE publications. Open every link and read the paper before "
                        "you cite it. Problem, method and results are taken from each paper's abstract only.", st["sub"]))
        for n, p in enumerate(rows, 1):
            story.extend(_paper_block(n, p, st))
        story.append(_p("6. Comparative synthesis", st["h"]))
        story.append(_p(papers.get("synthesis") or NOT_YET, st["body"]))
        story.append(_p("7. References (IEEE style)", st["h"]))
        for n, p in enumerate(rows, 1):
            story.append(Paragraph(f"[{n}] {escape(_t(p.get('citation', '')))} " + _link(p["url"], "link"), st["body"]))
    else:
        story.append(_p(NOT_YET, st["body"]))
    doc.build(story)
    return out.getvalue()
