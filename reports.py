"""
reports.py - Stage 4 and 5: the IEEE-style paper and the JNTUA-style project book.

The AI writes the text from the student's real project: the plan, the build sections and the notes the student
saved after each section. Two honesty rules are built into every prompt:
  1. The AI must NOT invent measurements or results. Where a real number is needed it writes [STUDENT: ...].
  2. The AI may only list references it is sure exist. The app still tells the student to check each one.
"""

import re

import figures
import llm

# ---------------------------------------------------------------------------
# What the student must fill in (the "book details" form)
# ---------------------------------------------------------------------------
DETAIL_FIELDS = [
    ("college", "College name"),
    ("department", "Department (for example Electronics and Communication Engineering)"),
    ("university", "University"),
    ("academic_year", "Academic year (for example 2025-2026)"),
    ("guide_name", "Project guide name"),
    ("guide_designation", "Guide designation (for example Assistant Professor)"),
    ("hod_name", "Head of the Department name"),
    ("principal_name", "Principal name"),
    ("team_members", "Team members, one per line, as: Name - Roll number"),
]
DEFAULT_DETAILS = {
    "college": "", "department": "", "university": "Jawaharlal Nehru Technological University Anantapur",
    "academic_year": "", "guide_name": "", "guide_designation": "Assistant Professor", "hod_name": "",
    "principal_name": "", "team_members": "",
    "font": "Times New Roman", "font_size": 12, "line_spacing": 1.5,
}
FONTS = ["Times New Roman", "Arial", "Calibri"]

HONESTY = """Honesty rules (very important):
- Write ONLY about what this project really is and what the student's notes say they did.
- NEVER invent measurements, accuracy figures, test results, tables of numbers or dates. Where a real number is
  needed and the notes or evidence do not give it, describe the result in words without a number. NEVER write a
  placeholder such as [STUDENT: ...] or any text asking the student to add something: the document must be complete.
- Plain, formal academic English that a final-year B.Tech student could have written. Third person. No marketing words."""

REF_RULE = """References: list only works you are sure exist (well-known textbooks, official standards, official
documentation, or sources named in the project notes). Format each one in IEEE style. If unsure, give fewer. Never invent
authors, titles, DOIs, page numbers or links."""


def _clean_paragraphs(value):
    return [" ".join(str(p).split()) for p in (value or []) if str(p).strip()] if isinstance(value, list) else []


def _clean_sections(value):
    out = []
    for s in value or []:
        if isinstance(s, dict) and str(s.get("heading", "")).strip():
            paras = _clean_paragraphs(s.get("paragraphs"))
            if paras:
                out.append({"heading": " ".join(str(s["heading"]).split())[:120], "paragraphs": paras})
    return out


# ---------------------------------------------------------------------------
# The project facts the AI is given
# ---------------------------------------------------------------------------
def project_facts(student, idea, plan, chosen_title, notes, evidence=None, scores=None, brief=None, base_papers=None):
    """One text block describing the real project. `notes` is {section_id: student's saved note}."""
    import categories
    lines = [f"Branch: {student.get('branch', '')}", f"Domain: {student.get('domain', '')}",
             f"Project category: {categories.tag_line(idea)}",
             f"Project title: {chosen_title or idea['title']}",
             f"Problem it solves: {idea.get('problem', '')}", f"Expected outcome: {idea.get('outcome', '')}",
             f"Summary: {plan.get('summary', '')}", f"How it works: {plan.get('how_it_works', '')}"]
    lines.append("Materials: " + "; ".join(f"{m['item']} (for {m['purpose']})" for m in plan["materials"][:15]))
    if plan.get("software_tools"):
        lines.append("Software and tools: " + "; ".join(plan["software_tools"]))
    lines.append("Block diagram: " + "; ".join(f"{l['from']} -> {l['to']}" for l in plan.get("links", [])))
    out = plan.get("expected_output") or {}
    lines.append("Expected output: " + str(out.get("description", "")))
    lines.append("How the result is verified: " + "; ".join(out.get("how_to_verify", [])))
    lines.append("Build sections and what the student recorded after each one:")
    for s in plan["sections"]:
        note = (notes.get(s["id"]) or "").strip() or "(no note saved)"
        lines.append(f"  Section {s['id']}: {s['title']} - goal: {s.get('goal', '')}. Student's note: {note}")
    if brief and brief.get("statement"):
        lines.append("Problem statement written for this project (keep its meaning): " + brief["statement"])
        if brief.get("proposed"):
            lines.append("Proposed solution statement: " + brief["proposed"])
    if base_papers:
        lines.append("IEEE base papers the student chose (real, cite them in the literature survey as [n] by author and year, "
                     "and say only what their titles and abstracts support): " + " | ".join(
                         f"{p.get('citation', p['title'])}" for p in base_papers))
    lines += evidence_lines(plan, evidence, scores)
    return "\n".join(lines)


def evidence_lines(plan, evidence=None, scores=None):
    """What the student really recorded: screenshots (as described by the AI), their answers, and section test scores."""
    evidence, scores = evidence or {}, scores or {}
    out = []
    for s in plan["sections"]:
        ev, score = evidence.get(s["id"]), scores.get(s["id"])
        if not ev and score is None:
            continue
        parts = []
        if ev:
            review = ev.get("review") or {}
            if ev.get("note"):
                parts.append(f"the student says the picture shows: {ev['note']}")
            if review.get("seen"):
                parts.append(f"the picture, as described by the AI reviewer: {review['seen']}")
            if review.get("matches"):
                parts.append("matches the expected output: " + "; ".join(review["matches"][:3]))
            if review.get("missing"):
                parts.append("not visible in the picture: " + "; ".join(review["missing"][:3]))
            answers = [" ".join(str(a).split())[:220] for a in ev.get("answers") or [] if str(a).strip()]
            qs = review.get("questions") or []
            for i, a in enumerate(answers[:3]):
                parts.append(f"student's own answer to \"{qs[i] if i < len(qs) else 'a check question'}\": {a}")
        if score is not None:
            parts.append(f"score in the section test: {score} percent")
        out.append(f"  Evidence for section {s['id']} ({s['title']}): " + " | ".join(parts))
    if out:
        out.insert(0, "Evidence the student uploaded while building (use it for the Results and Discussion; it is the only "
                      "source of observed values):")
    return out


# ---------------------------------------------------------------------------
# IEEE-style paper
# ---------------------------------------------------------------------------
PAPER_SYSTEM = f"""You are Ideopal. You help a final-year B.Tech student in India write a short conference-style
paper (about 4 to 6 pages, IEEE style) about THEIR OWN project.

{HONESTY}

Sections, in this order, each with 1 to 3 paragraphs: Introduction, Related Work, Proposed System, Implementation,
Results and Discussion, Conclusion and Future Work. The abstract is one paragraph of 120 to 180 words. Give 4 to 6 keywords.
{REF_RULE}
Respond ONLY with valid JSON in the shape given."""

PAPER_SHAPE = """{
  "title": "paper title",
  "abstract": "one paragraph",
  "keywords": ["keyword"],
  "sections": [{"heading": "Introduction", "paragraphs": ["paragraph"]}],
  "references": ["[1] A. Author, Title of book, Publisher, Year."]
}"""


def validate_paper(data):
    title = " ".join(str(data.get("title", "")).split())
    abstract = " ".join(str(data.get("abstract", "")).split())
    sections = _clean_sections(data.get("sections"))
    if not title or not abstract or len(sections) < 4:
        raise ValueError("The paper is missing its title, abstract or sections.")
    kw = [str(k).strip() for k in data.get("keywords") or [] if str(k).strip()][:8]
    refs = [" ".join(str(r).split()) for r in data.get("references") or [] if str(r).strip()]
    return {"title": title, "abstract": abstract, "keywords": kw, "sections": sections, "references": refs}


def demo_paper(facts_title):
    return {"title": facts_title, "abstract": "[Demo] Add a Google key to get a real draft. " + facts_title +
            " is a final-year project. This placeholder shows where the abstract will appear.",
            "keywords": ["demo", "project"],
            "sections": [{"heading": h, "paragraphs": ["[Demo text. A real draft appears when an API key is set.]"]}
                         for h in ("Introduction", "Related Work", "Proposed System", "Implementation",
                                   "Results and Discussion", "Conclusion and Future Work")],
            "references": []}


def write_paper(facts, title):
    """Return (paper, is_demo)."""
    user = f"Project facts:\n{facts}\n\nReturn JSON in exactly this shape:\n{PAPER_SHAPE}"
    try:
        return llm.ask_json(PAPER_SYSTEM, user, validate_paper, max_tokens=6000), False
    except llm.NoApiKey:
        return demo_paper(title), True


# ---------------------------------------------------------------------------
# JNTUA-style project book: about 50 to 60 pages
# ---------------------------------------------------------------------------
# The outline below decides the length. Every subsection is written to about 300 words, and the AI writes three
# subsections per call, so no single answer is long enough to be cut off.
WORDS_PER_SUBSECTION = "230 to 290"


def chapter_outline(plan):
    """[(chapter title, [(subsection heading, what it must cover), ...]), ...] built from the student's real plan."""
    parts = [m["item"] for m in plan["materials"][:6]]
    tools = [t.split(" - ")[0] for t in plan.get("software_tools", [])[:3]]
    outline = [
        ("Introduction", [
            ("Background of the domain", "What this field is, where it is used, why it matters today."),
            ("Motivation", "Why the team chose this project and what real situation inspired it."),
            ("Problem statement", "The exact problem, who faces it and what goes wrong at present."),
            ("Objectives", "Four to six clear objectives of the project, written as a flowing paragraph."),
            ("Scope of the project", "What the project covers and what kind of users or places it suits."),
            ("Limitations", "What the project does not do, and the limits of the build."),
            ("Methodology", "The approach followed from study to design, build, test and documentation."),
            ("Organisation of the book", "One short paragraph for each chapter saying what it contains."),
        ]),
        ("Literature Survey", [
            ("Overview of the field", "How this area developed and the main ideas in it."),
            ("Existing approaches", "The common ways this problem is solved today, in general terms."),
            ("Technologies commonly used", "Typical hardware, software and methods used in such systems."),
            ("Strengths of the existing approaches", "What the existing approaches do well."),
            ("Weaknesses of the existing approaches", "Cost, complexity, accuracy, availability or usability limits."),
            ("Research gap", "The gap the project tries to fill."),
            ("How this project addresses the gap", "The specific choices that make this project different."),
            ("Summary of the survey", "A short wrap-up that leads into the design chapter."),
        ]),
        ("System Design", [
            ("Overall architecture", "The whole system at a glance and how the parts are organised."),
            ("Block diagram description", "Walk through the block diagram one block at a time."),
            ("Working principle", "How the system works from input to output, in simple steps."),
            ("Data and signal flow", "What information or signals move between the blocks and in what form."),
            ("Design considerations", "Accuracy, speed, power, cost, size and ease of use."),
            ("Selection of components and tools", "Why each main part and tool was chosen over alternatives."),
            ("Design constraints", "Budget, time, availability of parts and skills of the team."),
            ("Safety and reliability", "Safety care taken and how reliability was kept in mind."),
        ]),
        ("Hardware and Software Description", (
            [(f"{p}", f"What {p} is, how it works, why it was chosen, and how it is used in this project.") for p in parts]
            + [(f"{t}", f"What {t} is and exactly how it is used in this project.") for t in tools]
            + [("Power and wiring overview", "How power and connections are arranged across the whole project.")])),
        ("Implementation", (
            [(f"Section {s['id']}: {figures._clean_title(s['title'])}", f"Goal: {s.get('goal', '')}. Describe how it was built, in the order done, "
                                                   "using the student's note for this section.") for s in plan["sections"]]
            + [("Integration of all parts", "How the finished sections were joined into one working system."),
               ("Testing procedure", "How each part and the whole system were tested."),
               ("Problems faced and solutions", "Difficulties met during the build and how they were solved.")])),
        ("Results and Discussion", [
            ("Test setup", "The arrangement used for the final tests, taken from the evidence entries and the build notes."),
            ("Test procedure", "Step by step, how the final tests were carried out, following the build sections the evidence covers."),
            ("Observations", "What was actually observed, section by section, from the evidence entries: the student's notes, what each picture shows, and the section test scores. Name each section and its picture. If no evidence gives a value, describe the observation in words without a number."),
            ("Verification against the expected output", "Compare what the evidence shows with the expected output, check by check. Say honestly where a picture or note shows a check was only partly met."),
            ("Discussion", "What the observed results mean and why the system behaved as it did, based on the evidence entries."),
            ("Comparison with the objectives", "Each objective and whether the evidence shows it was met."),
            ("Challenges and lessons learnt", "Technical and teamwork lessons, using the student's own answers to the evidence questions about what was hard and how it was solved."),
        ]),
        ("Conclusion and Future Scope", [
            ("Conclusion", "A clear conclusion of the whole project."),
            ("Advantages", "The benefits of this system."),
            ("Applications", "Where and by whom this system can be used."),
            ("Limitations of the present work", "Honest limits of the finished project."),
            ("Future scope", "Three to five sensible upgrades, drawn from the plan's upgrade ideas."),
        ]),
    ]
    return minor_outline(outline) if plan.get("category") == "minor" else outline


MINOR_KEEP = {
    "Introduction": ["Background of the domain", "Problem statement", "Objectives", "Methodology"],
    "Literature Survey": ["Overview of the field", "Existing approaches", "Research gap"],
    "System Design": ["Overall architecture", "Block diagram description", "Working principle",
                      "Selection of components and tools"],
    "Results and Discussion": ["Test setup", "Observations", "Verification against the expected output", "Discussion"],
    "Conclusion and Future Scope": ["Conclusion", "Future scope"],
}


def minor_outline(outline):
    """A mini project report: the same chapters, fewer subsections, so the report runs to about 30 pages."""
    short = []
    for title, subs in outline:
        if title in MINOR_KEEP:
            keep = MINOR_KEEP[title]
            subs = [s for s in subs if s[0] in keep]
        elif title == "Hardware and Software Description":
            subs = [s for s in subs if s[0] != "Power and wiring overview"][:4]
        elif title == "Implementation":
            subs = [s for s in subs if s[0] != "Integration of all parts"]
        short.append((title, subs))
    return short


GROUP_SIZE = 3

CHAPTER_SYSTEM = f"""You are Ideopal. You write part of ONE chapter of a final-year B.Tech project book (JNTUA style)
about the student's own project (a major project in the final year, or a smaller minor project in the second or third year, as the
project facts say). A major book is about 55 pages and a minor report about 30, so each subsection must be full and detailed.

{HONESTY}

For EACH subsection asked for, write {WORDS_PER_SUBSECTION} words in exactly 3 paragraphs of 70 to 100 words each. Use the subsection headings exactly as given.
In the Results and Discussion chapter, every statement about what happened must come from the evidence entries in the project facts. General background knowledge (how a component works, what a technique is) may be explained in full. Facts about THIS project must
come only from the project facts. Respond ONLY with valid JSON in the shape given."""

CHAPTER_SHAPE = """{"sections": [{"heading": "subsection heading exactly as given", "paragraphs": ["paragraph"]}]}"""


def make_validate_group(expected):
    def validate(data):
        sections = _clean_sections(data.get("sections"))
        by_heading = {s["heading"].strip().lower(): s for s in sections}
        out = []
        for i, heading in enumerate(expected):
            s = by_heading.get(heading.strip().lower()) or (sections[i] if i < len(sections) else None)
            if not s:
                raise ValueError(f"The subsection '{heading}' is missing.")
            if sum(len(p.split()) for p in s["paragraphs"]) < 200:
                raise ValueError(f"The subsection '{heading}' is too short.")
            out.append({"heading": heading, "paragraphs": s["paragraphs"]})
        return {"sections": out}
    return validate


def demo_group(headings):
    return {"sections": [{"heading": h, "paragraphs": ["[Demo text. A real subsection appears when an API key is set.]"]}
                         for h in headings]}


ABSTRACT_SYSTEM = f"""You are Ideopal. Write the abstract (200 to 300 words, two paragraphs) of a final-year
B.Tech project book about the student's own project.
{HONESTY}
Respond ONLY with valid JSON: {{"abstract": "text", "references": ["[1] IEEE style reference"]}}.
{REF_RULE}"""


def validate_abstract(data):
    text = " ".join(str(data.get("abstract", "")).split())
    if len(text) < 40:
        raise ValueError("The abstract is empty.")
    refs = [" ".join(str(r).split()) for r in data.get("references") or [] if str(r).strip()]
    return {"abstract": text, "references": refs}


def count_groups(plan):
    return 1 + sum(-(-len(subs) // GROUP_SIZE) for _, subs in chapter_outline(plan))


def write_book(facts, title, plan, progress=None, resume=None, checkpoint=None):
    """Return (book, is_demo). book = {"abstract","chapters":[{"title","sections"}],"references"}.

    resume: a partly finished book from an earlier try (its finished groups are not written again).
    checkpoint(partial_book): called after every group so a failure never loses the work already done.
    """
    outline = chapter_outline(plan)
    total = count_groups(plan)
    done = 0
    book = resume if resume and resume.get("partial") else {"partial": True, "abstract": "", "chapters": [],
                                                              "references": []}
    heading_list = "\n".join(f"Chapter {n}: {t}: " + "; ".join(h for h, _ in subs)
                             for n, (t, subs) in enumerate(outline, 1))
    try:
        if not book["abstract"]:
            ab = llm.ask_json(ABSTRACT_SYSTEM, f"Project facts:\n{facts}", validate_abstract, max_tokens=2500)
            book["abstract"], book["references"] = ab["abstract"], ab["references"]
            if checkpoint:
                checkpoint(book)
        if not book.get("diagrams"):                       # project-specific diagrams for every chapter (one call)
            try:
                book["diagrams"] = figures.generate_book_diagrams(facts)
            except llm.NoApiKey:
                raise
            except Exception as error:                     # the book still gets the diagrams made from the plan
                llm.log(f"book diagrams skipped: {str(error)[:150]}")
                book["diagrams"] = []
            if checkpoint:
                checkpoint(book)
        done += 1
        if progress:
            progress(done / total, "Abstract and diagrams ready")
        for n, (ch_title, subs) in enumerate(outline, 1):
            existing = next((c for c in book["chapters"] if c["title"] == ch_title), None)
            if existing is None:
                existing = {"title": ch_title, "sections": []}
                book["chapters"].append(existing)
            have = {s["heading"] for s in existing["sections"]}
            for g in range(0, len(subs), GROUP_SIZE):
                group = subs[g:g + GROUP_SIZE]
                done += 1
                if all(h in have for h, _ in group):
                    continue
                asked = "\n".join(f"- {h}: {brief}" for h, brief in group)
                user = (f"Project facts:\n{facts}\n\nThe whole book has these chapters and subsections (for context, so you "
                        f"do not repeat what other subsections cover):\n{heading_list}\n\nNow write ONLY these subsections of "
                        f"Chapter {n}: {ch_title}\n{asked}\n\nReturn JSON in exactly this shape:\n{CHAPTER_SHAPE}")
                data = llm.ask_json(CHAPTER_SYSTEM, user, make_validate_group([h for h, _ in group]), max_tokens=6000,
                                    retries=2)
                existing["sections"].extend(data["sections"])
                if checkpoint:
                    checkpoint(book)
                if progress:
                    progress(min(done / total, 1.0), f"Chapter {n}: {ch_title} ({len(existing['sections'])} of {len(subs)})")
        book["partial"] = False
        return book, False
    except llm.NoApiKey:
        chapters = [{"title": t, "sections": demo_group([h for h, _ in subs])["sections"]} for t, subs in outline]
        return {"partial": False, "abstract": "[Demo] A real abstract appears when an API key is set for " + title + ".",
                "chapters": chapters, "references": []}, True


RESULTS_TITLE = "Results and Discussion"


def rewrite_results(book, facts, plan, progress=None):
    """Write the Results and Discussion chapter again, from the evidence now in `facts`. The other chapters stay as they are.
    Returns a new book dict. Raises llm.NoApiKey or another error if the AI cannot be used."""
    outline = dict(chapter_outline(plan))
    subs = outline[RESULTS_TITLE]
    heading_list = "\n".join(f"Chapter {n}: {t}: " + "; ".join(h for h, _ in sb) for n, (t, sb) in enumerate(chapter_outline(plan), 1))
    number = [t for t, _ in chapter_outline(plan)].index(RESULTS_TITLE) + 1
    written = []
    for g in range(0, len(subs), GROUP_SIZE):
        group = subs[g:g + GROUP_SIZE]
        asked = "\n".join(f"- {h}: {brief}" for h, brief in group)
        user = (f"Project facts:\n{facts}\n\nThe whole book has these chapters and subsections (for context, so you "
                f"do not repeat what other subsections cover):\n{heading_list}\n\nNow write ONLY these subsections of "
                f"Chapter {number}: {RESULTS_TITLE}\n{asked}\n\nReturn JSON in exactly this shape:\n{CHAPTER_SHAPE}")
        data = llm.ask_json(CHAPTER_SYSTEM, user, make_validate_group([h for h, _ in group]), max_tokens=6000, retries=2)
        written.extend(data["sections"])
        if progress:
            progress(min((g + GROUP_SIZE) / len(subs), 1.0), f"Results and Discussion ({len(written)} of {len(subs)})")
    chapters = [dict(c, sections=written) if c["title"] == RESULTS_TITLE else c for c in book["chapters"]]
    return dict(book, chapters=chapters)


def book_words(book):
    words = len(str(book.get("abstract", "")).split())
    for ch in book.get("chapters", []):
        for s in ch["sections"]:
            words += sum(len(p.split()) for p in s["paragraphs"])
    return words


def estimate_pages(book, details, plan=None):
    """A rough page count of the Word file (JNTUA margins). The real count depends on the font and on pictures."""
    size = int(details.get("font_size") or 12)
    spacing = float(details.get("line_spacing") or 1.5)
    per_page = 370 * (12 / size) ** 2 * (1.5 / spacing)
    return int(round(10 + book_words(book) / per_page + 4))
