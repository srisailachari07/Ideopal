"""projectpdf.py - the Project Technical Brief and Literature Foundation PDF.

Layout: 1 Problem Statement, 2 IEEE Base Papers, (comparative synthesis), 3 What This Project Proposes (with stage table
and software), 4 Project Abstract and keywords. Parts that are not written yet say so instead of being left blank."""
import io
from xml.sax.saxutils import escape

from ideapdf import INK, SLATE, TEAL, _bullets, _styles
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NOT_YET = "Not written yet. Open My projects, press the button for this part, then download the PDF again."


def _t(text):
    """Text safe for the built-in PDF fonts: unusual characters become plain ones, so no black boxes."""
    text = str(text or "")
    for a, b in {"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "•": "-",
                 "−": "-", " ": " ", "→": "->", "µ": "u", "μ": "u", "≤": "<=", "≥": ">=",
                 "Ω": "ohm", "·": "."}.items():
        text = text.replace(a, b)
    return text.encode("latin-1", "replace").decode("latin-1")


def _e(text):
    return escape(_t(text))


def _link(url, label=None):
    return f'<link href="{escape(url, {chr(34): "&quot;"})}" color="#1F5FBF"><u>{_e(label or url)}</u></link>'


def software_list(idea, plan=None):
    items = list((plan or {}).get("software_tools") or []) or list(idea.get("software_needed") or [])
    stack = [str(t) for t in ((plan or {}).get("tech_stack") or idea.get("tech_stack") or [])]
    out = []
    for x in items + stack:
        if str(x).strip() and str(x).strip().lower() not in {o.lower() for o in out}:
            out.append(str(x).strip())
    return out


def _numbered(title):
    class Numbered(rl_canvas.Canvas):
        """Adds 'Page x of y' at the bottom of every page."""
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._saved = []

        def showPage(self):
            self._saved.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._saved)
            for state in self._saved:
                self.__dict__.update(state)
                self.setFont("Helvetica", 8)
                self.setFillColor(SLATE)
                self.drawString(20 * mm, 10 * mm, _t(f"Project Summary & IEEE Base Papers - {title}")[:95])
                self.drawRightString(190 * mm, 10 * mm, f"Page {self._pageNumber} of {total}")
                super().showPage()
            super().save()
    return Numbered


def _paper_block(n, p, st):
    body = ParagraphStyle("pb", parent=st["body"], fontSize=9.5, leading=13)
    head = ParagraphStyle("ph", parent=st["body"], fontName="Helvetica-Bold", fontSize=10.5, leading=14, textColor=INK, spaceBefore=8)
    authors = ", ".join(p.get("authors") or []) or "not listed in the index"
    affs = "; ".join(p.get("affiliations") or [])
    kind = "IEEE journal" if "journal" in (p.get("type") or "") else "IEEE conference" if "proceedings" in (p.get("type") or "") else "IEEE"
    details = [f"Vol. {p['volume']}" if p.get("volume") else "", f"No. {p['issue']}" if p.get("issue") else "",
               f"pp. {p['pages']}" if p.get("pages") else "", str(p["year"]) if p.get("year") else ""]
    venue = ", ".join([p.get("venue") or kind] + [d for d in details if d])
    method = " ".join(x for x in (p.get("method", ""), p.get("results", "")) if x)
    return [Paragraph(f"[Base Paper {n}] {_e(p['title'])}", head),
            Paragraph(f"<b>Authors:</b> {_e(authors)}" + (f" ({_e(affs)})" if affs else "") , body),
            Paragraph(f"<b>Publication:</b> {_e(kind)}: {_e(venue)}", body),
            Paragraph(f"<b>DOI &amp; Links:</b> {_link(p['url'])} | {_link(p.get('s2_url') or p['url'], 'Semantic Scholar record')}", body),
            Paragraph(f"<b>Paper Abstract &amp; Core Problem:</b> {_e(p.get('problem', ''))}", body),
            Paragraph(f"<b>Methodology &amp; Key Results:</b> {_e(method)}", body)]


def project_pdf(student, idea, branch, domain, brief=None, papers=None, plan=None, details=None):
    """brief: from problem.py; papers: {"papers": [...], "synthesis": "..."} from basepapers.py; details: the student's college details."""
    st = _styles()
    brief, papers, details = brief or {}, papers or {}, details or {}
    title = idea.get("title", "Project")
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=20 * mm,
                            title=_t(title), author="Ideopal")
    big = ParagraphStyle("big", parent=st["title"], fontSize=15, leading=18, textColor=TEAL, alignment=0)
    h1 = ParagraphStyle("h1", parent=st["h"], fontSize=13, textColor=INK, spaceBefore=14)
    body = ParagraphStyle("bd", parent=st["body"], fontSize=10, leading=14, alignment=4)
    dept = details.get("department") or f"Department of {branch}"
    college = details.get("college") or ""
    story = [Paragraph("PROJECT TECHNICAL BRIEF &amp; LITERATURE FOUNDATION", big), Spacer(1, 4),
             Paragraph(_e(title), ParagraphStyle("tt", parent=st["title"], fontSize=19, leading=23, textColor=INK, alignment=0)),
             Paragraph(f"<b>Prepared &amp; Literature Surveyed by:</b> {_e(student['name'])} ({_e(student['roll_no'])})", st["body"]),
             Paragraph(_e(f"{dept}, {college}" if college else f"{dept}  |  {domain}"), st["sub"]),
             HRFlowable(width="100%", color=TEAL, thickness=1)]

    # 1 problem statement
    story.append(Paragraph("1. Problem Statement", h1))
    story.append(Paragraph("<b>Core Problem:</b> " + _e(brief.get("statement") or NOT_YET), body))
    if brief.get("limitations"):
        story.append(Paragraph("Existing approaches suffer from these limitations:", st["body"]))
        for l in brief["limitations"]:
            story.append(Paragraph(f"<b>{_e(l['title'])}:</b> {_e(l['text'])}" if l.get("title") else _e(l["text"]), body))
    if brief.get("objectives"):
        story.append(Paragraph("Objectives", st["label"]))
        story.append(_bullets([_t(o) for o in brief["objectives"]], st["body"]))
    if brief.get("scope"):
        story.append(Paragraph("<b>Scope:</b> " + _e(brief["scope"]), body))

    # 2 base papers
    rows = papers.get("papers") or []
    story.append(Paragraph(f"2. {({3: 'Three', 4: 'Four'}.get(len(rows)) or len(rows) or 'Three')} Foundational IEEE Base Papers for the Problem Statement", h1))
    if rows:
        story.append(Paragraph("The following peer-reviewed IEEE publications are related to this project's problem and method. "
                               "Every link opens the real paper. Open and read each one before you cite it. Problem, method and "
                               "results are taken from each paper's abstract only.", st["sub"]))
        for n, p in enumerate(rows, 1):
            story.append(KeepTogether(_paper_block(n, p, st)))
        story.append(Paragraph("Comparative Synthesis", st["label"]))
        story.append(Paragraph(_e(papers.get("synthesis") or NOT_YET), body))
        story.append(Paragraph("References (IEEE style)", st["label"]))
        for n, p in enumerate(rows, 1):
            story.append(Paragraph(f"[{n}] {_e(p.get('citation', ''))}", ParagraphStyle("rf", parent=st["body"], fontSize=9, leading=12)))
    else:
        story.append(Paragraph(_e(papers.get("error") or NOT_YET), body))

    # 3 proposal
    story.append(Paragraph("3. What This Project Proposes", h1))
    story.append(Paragraph(_e(brief.get("proposed") or NOT_YET), body))
    sections = (plan or {}).get("sections") or []
    if sections:
        cell = ParagraphStyle("cell", parent=st["body"], fontSize=8.5, leading=11)
        cellb = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
        data = [[Paragraph(x, cellb) for x in ("Stage", "Software Module", "Proposed Function &amp; Key Parameters")]]
        for n, s in enumerate(sections, 1):
            data.append([Paragraph(f"Stage {n}", cell), Paragraph(_e(s.get("title", "")), cell), Paragraph(_e(s.get("goal", "")), cell)])
        table = Table(data, colWidths=[18 * mm, 55 * mm, 97 * mm], repeatRows=1)
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), TEAL), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C9D2DF")),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F7F8")])]))
        story += [Spacer(1, 4), table]
    sw = software_list(idea, plan)
    story.append(Paragraph("Software and tools used", st["label"]))
    story.append(_bullets([_t(x) for x in sw], st["body"]) if sw else Paragraph("Not specified yet.", st["body"]))

    # 4 abstract
    story.append(Paragraph("4. Project Abstract", h1))
    story.append(Paragraph(_e(brief.get("abstract") or NOT_YET), body))
    if brief.get("keywords"):
        story.append(Paragraph("<b>Keywords:</b> " + _e(", ".join(brief["keywords"])), st["body"]))
    doc.build(story, canvasmaker=_numbered(title))
    return out.getvalue()
