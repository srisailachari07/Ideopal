"""ideapdf.py - a PDF of project ideas only (no build, no paper, no book), to read, print or share with a guide."""

import io
from xml.sax.saxutils import escape

import categories
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

INK, TEAL, SLATE = colors.HexColor("#12203A"), colors.HexColor("#1F7A80"), colors.HexColor("#5A6478")


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], fontName="Helvetica-Bold", fontSize=20, textColor=INK, alignment=0),
        "sub": ParagraphStyle("s", parent=base["Normal"], fontSize=10, textColor=SLATE, spaceAfter=10),
        "h": ParagraphStyle("h", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=13, textColor=INK,
                            spaceBefore=12, spaceAfter=3),
        "tag": ParagraphStyle("g", parent=base["Normal"], fontSize=9, textColor=TEAL, spaceAfter=4),
        "body": ParagraphStyle("b", parent=base["Normal"], fontSize=10, leading=14, spaceAfter=3),
        "label": ParagraphStyle("l", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=10, textColor=INK,
                                spaceBefore=3),
    }


def _bullets(items, style):
    items = items or ["Not specified"]
    return ListFlowable([ListItem(Paragraph(escape(str(x)), style), leftIndent=10) for x in items],
                        bulletType="bullet", bulletFontSize=6, leftIndent=12)


def ideas_pdf(ideas, student, domain, branch):
    """ideas: the idea dicts from agent.py. Returns the PDF as bytes."""
    st = _styles()
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                            title="Project ideas", author="Ideopal")
    story = [Paragraph("Project ideas", st["title"]),
             Paragraph(escape(f"{branch}, {domain}  |  for {student['name']} ({student['roll_no']})"), st["sub"]),
             HRFlowable(width="100%", color=TEAL, thickness=1)]
    for n, idea in enumerate(ideas, 1):
        tags = " | ".join(x for x in (categories.label(idea), f"Difficulty: {idea.get('difficulty')}" if idea.get("difficulty") else "",
                                      f"Cost: Rs. {idea['estimated_cost_inr']}" if idea.get("estimated_cost_inr") else "") if x)
        block = [Paragraph(escape(f"{n}. {idea['title']}"), st["h"]), Paragraph(escape(tags), st["tag"]),
                 Paragraph("<b>Problem:</b> " + escape(idea.get("problem", "")), st["body"]),
                 Paragraph("<b>What is new:</b> " + escape(idea.get("novelty", "")), st["body"]),
                 Paragraph("<b>Outcome:</b> " + escape(idea.get("outcome", "")), st["body"]),
                 Paragraph("You will need", st["label"]),
                 _bullets(idea.get("materials_needed") or idea.get("key_components"), st["body"]),
                 Paragraph("Software", st["label"]), _bullets(idea.get("software_needed"), st["body"]),
                 Paragraph("Skills", st["label"]), _bullets(idea.get("skills_needed"), st["body"])]
        if idea.get("inspired_by"):
            block.append(Paragraph(escape("Inspired by: " + idea["inspired_by"]), st["sub"]))
        story.append(KeepTogether(block[:6]))
        story.extend(block[6:])
        story.append(Spacer(1, 4))
    story.append(Paragraph("Prices are approximate. Check them before you buy anything.", st["sub"]))
    doc.build(story)
    return out.getvalue()
