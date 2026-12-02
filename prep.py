"""
prep.py - review and viva preparation: viva questions with model answers, a demo script, a GitHub README, and the
slides for project reviews 1, 2 and 3. Written from the student's own plan and notes, with the same honesty rules as the
paper and book: no invented results (use [STUDENT: ...]) and no invented references.
"""

import io
import re

import llm
from docexport import PLACEHOLDER
from reports import HONESTY, _clean_paragraphs

# ---------------------------------------------------------------------------
# Viva questions
# ---------------------------------------------------------------------------
VIVA_SYSTEM = f"""You are Ideopal. You prepare a final-year B.Tech student for the viva voce (oral exam) on THEIR OWN project.

{HONESTY}

Write 20 questions an external examiner is likely to ask, in four groups of 5: "Basics" (concepts behind the project),
"Design choices" (why this part, this method, this value), "Your project" (how it works, what you did, what went wrong),
and "Results and future" (testing, limits, improvements). Give a model answer for each, 2 to 4 sentences, simple English,
in the first person ("I used ... because ..."), using only facts from the project facts and general knowledge.
Respond ONLY with valid JSON in the shape given."""

VIVA_SHAPE = """{"questions": [{"group": "Basics", "question": "text", "answer": "text"}]}"""


def validate_viva(data):
    out = []
    for q in data.get("questions") or []:
        if isinstance(q, dict) and str(q.get("question", "")).strip() and str(q.get("answer", "")).strip():
            out.append({"group": " ".join(str(q.get("group", "General")).split()) or "General",
                        "question": " ".join(str(q["question"]).split()), "answer": " ".join(str(q["answer"]).split())})
    if len(out) < 10:
        raise ValueError("At least 10 viva questions are needed.")
    return out


def demo_viva():
    return [{"group": "Basics", "question": f"[Demo] Question {i}?", "answer": "[Demo] A real answer appears when an API key is set."}
            for i in range(1, 6)]


# ---------------------------------------------------------------------------
# Demo script
# ---------------------------------------------------------------------------
DEMO_SYSTEM = f"""You are Ideopal. You write a 5 to 7 minute live demo script for a final-year B.Tech student's project review.

{HONESTY}

Give: a 2 sentence opening, 6 to 9 demo steps (each: what to show, what to say, minutes), 4 things that can go wrong in the
demo with a quick fix for each, and a 2 sentence closing. Use only what the project facts say the project does.
Respond ONLY with valid JSON in the shape given."""

DEMO_SHAPE = """{"opening": "text", "steps": [{"show": "what to show", "say": "what to say", "minutes": 1}],
 "if_it_fails": [{"problem": "text", "fix": "text"}], "closing": "text"}"""


def validate_demo(data):
    steps = []
    for s in data.get("steps") or []:
        if isinstance(s, dict) and str(s.get("show", "")).strip():
            try:
                minutes = max(0, min(10, float(s.get("minutes", 1))))
            except (TypeError, ValueError):
                minutes = 1
            steps.append({"show": " ".join(str(s["show"]).split()), "say": " ".join(str(s.get("say", "")).split()),
                          "minutes": minutes})
    if len(steps) < 4:
        raise ValueError("The demo needs at least 4 steps.")
    fails = [{"problem": " ".join(str(f.get("problem", "")).split()), "fix": " ".join(str(f.get("fix", "")).split())}
             for f in data.get("if_it_fails") or [] if isinstance(f, dict) and str(f.get("problem", "")).strip()]
    return {"opening": " ".join(str(data.get("opening", "")).split()), "steps": steps, "if_it_fails": fails,
            "closing": " ".join(str(data.get("closing", "")).split())}


def demo_demo():
    return {"opening": "[Demo] A real script appears when an API key is set.",
            "steps": [{"show": f"[Demo] Step {i}", "say": "[Demo]", "minutes": 1} for i in range(1, 5)],
            "if_it_fails": [], "closing": "[Demo]"}


# ---------------------------------------------------------------------------
# README for GitHub
# ---------------------------------------------------------------------------
README_SYSTEM = f"""You are Ideopal. You write a GitHub README.md for a final-year B.Tech student's project.

{HONESTY}

Sections in Markdown: title, one-line summary, Problem, How it works, Components or tools (a table), How to build it
(short numbered steps from the project facts), How to run or test it, Results (use [STUDENT: ...] placeholders), Limitations,
Future work, Team, License line "[STUDENT: choose a licence, for example MIT]". About 300 to 500 words.
Respond ONLY with valid JSON: {{"readme": "the whole README as one Markdown string"}}"""


def validate_readme(data):
    text = str(data.get("readme", "")).strip()
    if len(text.split()) < 80:
        raise ValueError("The README is too short.")
    return text


# ---------------------------------------------------------------------------
# Review slides (three project reviews)
# ---------------------------------------------------------------------------
SLIDES_SYSTEM = f"""You are Ideopal. You prepare the slides for the three project reviews of a final-year B.Tech student (major project).

{HONESTY}

Review 1 (idea): title, problem, objectives, literature gap, proposed solution, block diagram placeholder, plan and timeline. 6 slides.
Review 2 (progress): recap, design, what is built so far (from the build sections), problems and fixes, remaining work. 6 slides.
Review 3 (final): recap, implementation, results (use [STUDENT: ...] placeholders for numbers), demo, conclusion, future work. 6 slides.
Each slide: a short title and 3 to 5 bullet points of at most 14 words each, plus a one-sentence speaker note.
Respond ONLY with valid JSON in the shape given."""

SLIDES_SYSTEM_MINOR = f"""You are Ideopal. You prepare the slides for the two project reviews of a second or third year B.Tech student's
minor (mini) project, which runs for only 3 to 5 weeks.

{HONESTY}

Review 1 (idea and plan): title, problem, objectives, proposed solution, block diagram placeholder, plan and timeline. 5 slides.
Review 2 (final): what was built, results (use [STUDENT: ...] placeholders for numbers), demo, conclusion, future work. 5 slides.
Each slide: a short title and 3 to 5 bullet points of at most 14 words each, plus a one-sentence speaker note.
Respond ONLY with valid JSON in the shape given."""

SLIDES_SHAPE = """{"reviews": [{"name": "Review 1", "slides": [{"title": "text", "bullets": ["text"], "note": "text"}]}]}"""


def validate_slides(data, expected=3):
    reviews = []
    for r in data.get("reviews") or []:
        slides = []
        for s in (r.get("slides") or []) if isinstance(r, dict) else []:
            if isinstance(s, dict) and str(s.get("title", "")).strip():
                bullets = _clean_paragraphs(s.get("bullets"))[:6]
                if bullets:
                    slides.append({"title": " ".join(str(s["title"]).split())[:90], "bullets": bullets,
                                   "note": " ".join(str(s.get("note", "")).split())})
        if len(slides) >= 3:
            reviews.append({"name": " ".join(str(r.get("name", "Review")).split()), "slides": slides})
    if len(reviews) < expected:
        raise ValueError(f"Slides for all {expected} reviews are needed.")
    return reviews[:expected]


def demo_slides(expected=3):
    return [{"name": f"Review {n}", "slides": [{"title": "[Demo] Slide", "bullets": ["[Demo] A real deck appears with an API key."],
                                                 "note": ""} for _ in range(4)]} for n in range(1, expected + 1)]


# ---------------------------------------------------------------------------
# One call per piece
# ---------------------------------------------------------------------------
def _ask(system, shape, facts, validate, max_tokens):
    return llm.ask_json(system, f"Project facts:\n{facts}\n\nReturn JSON in exactly this shape:\n{shape}", validate,
                        max_tokens=max_tokens, retries=1)


def write_piece(kind, facts, category="major"):
    """kind: viva, demo, readme or slides. Returns (data, is_demo). A minor project has two reviews, a major one three."""
    reviews = 2 if category == "minor" else 3
    table = {"viva": (VIVA_SYSTEM, VIVA_SHAPE, validate_viva, 6000, demo_viva),
             "demo": (DEMO_SYSTEM, DEMO_SHAPE, validate_demo, 3500, demo_demo),
             "readme": (README_SYSTEM, '{"readme": "markdown"}', validate_readme, 4000, lambda: "# [Demo] README\n"),
             "slides": (SLIDES_SYSTEM_MINOR if category == "minor" else SLIDES_SYSTEM, SLIDES_SHAPE,
                        lambda d: validate_slides(d, reviews), 7000, lambda: demo_slides(reviews))}
    system, shape, validate, tokens, demo = table[kind]
    try:
        return _ask(system, shape, facts, validate, tokens), False
    except llm.NoApiKey:
        return demo(), True


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------
def _add(paragraph, text, bold=None, size=None):
    from docexport import add_text
    return add_text(paragraph, text, bold=bold, size=size)


def viva_docx(viva, demo, title):
    from docx import Document
    from docx.shared import Pt
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(f"Viva and demo preparation: {title}", level=1)
    if viva:
        doc.add_heading("Viva questions and model answers", level=2)
        doc.add_paragraph("Learn the ideas, then answer in your own words. Examiners notice memorised answers.")
        group = None
        for i, q in enumerate(viva, 1):
            if q["group"] != group:
                group = q["group"]
                doc.add_heading(group, level=3)
            p = doc.add_paragraph()
            _add(p, f"Q{i}. {q['question']}", bold=True)
            _add(doc.add_paragraph(), q["answer"])
    if demo:
        doc.add_heading("Demo script", level=2)
        _add(doc.add_paragraph(), demo["opening"])
        for i, s in enumerate(demo["steps"], 1):
            p = doc.add_paragraph()
            _add(p, f"Step {i} ({s['minutes']:g} min). ", bold=True)
            _add(p, f"Show: {s['show']}. Say: {s['say']}")
        if demo["if_it_fails"]:
            doc.add_heading("If something goes wrong", level=3)
            for f in demo["if_it_fails"]:
                p = doc.add_paragraph(style="List Bullet")
                _add(p, f"{f['problem']}: ", bold=True)
                _add(p, f["fix"])
        _add(doc.add_paragraph(), demo["closing"])
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


INK, TEAL, SLATE = (0x12, 0x20, 0x3A), (0x1F, 0x7A, 0x80), (0x5A, 0x64, 0x78)


def slides_pptx(reviews, title, team_line=""):
    """One deck: a title slide, then the slides of Review 1, 2 and 3, each part introduced by a divider slide."""
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]

    def box(slide, x, y, w, h, text, size, color, bold=False):
        tf = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        run = p.add_run()
        run.text = text
        run.font.size, run.font.bold = Pt(size), bold
        run.font.color.rgb = RGBColor(*color)
        run.font.name = "Calibri"
        return tf

    def bar(slide):
        shape = slide.shapes.add_shape(1, 0, 0, Inches(0.25), prs.slide_height)
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor(*TEAL)
        shape.line.fill.background()

    s = prs.slides.add_slide(blank)
    bar(s)
    box(s, 1.0, 2.4, 11.3, 1.8, title, 40, INK, True)
    box(s, 1.0, 4.4, 11.3, 1.0, team_line or "[STUDENT: team names and guide]", 20, SLATE)
    for review in reviews:
        d = prs.slides.add_slide(blank)
        bar(d)
        box(d, 1.0, 3.0, 11.3, 1.4, review["name"], 36, TEAL, True)
        for slide in review["slides"]:
            sl = prs.slides.add_slide(blank)
            bar(sl)
            box(sl, 0.9, 0.5, 11.6, 1.0, slide["title"], 30, INK, True)
            tf = box(sl, 0.9, 1.7, 11.6, 4.6, "", 20, INK)
            first = True
            for bullet in slide["bullets"]:
                p = tf.paragraphs[0] if first else tf.add_paragraph()
                first = False
                p.space_after = Pt(10)
                r = p.add_run()
                r.text = "•  " + bullet
                r.font.size = Pt(22)
                r.font.name = "Calibri"
                r.font.color.rgb = RGBColor(*INK)
                if PLACEHOLDER.search(bullet):
                    r.font.color.rgb = RGBColor(0xB4, 0x53, 0x09)
            if slide.get("note"):
                sl.notes_slide.notes_text_frame.text = slide["note"]
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()
