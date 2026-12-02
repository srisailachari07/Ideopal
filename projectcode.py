"""
projectcode.py - everything the student needs to BUILD the project, collected from the section guides:
  - code_bundle(): a ZIP with every code file in place (later sections replace earlier versions), a README with the setup and
    run commands in order.
  - manual_docx(): a Word build manual: parts, tools, safety, and for every section the wiring, steps, complete code, tests,
    measurements and fixes.
  - write_missing(): writes the guides of the sections that have not been opened yet, so the downloads are complete.
The code is written by the AI and is not run by this app. The README and manual say so.
"""

import io
import zipfile

import buildguide
import db

NOT_TESTED = ("This code was written by an AI mentor from your project plan. It has not been run by the app. "
              "Run each section, fix any error with your guide, and test it yourself before you rely on it.")


def load_guides(student, idea, plan):
    key = buildguide.plan_key(idea)
    return {s["id"]: db.load_section(student["id"], key, s["id"]) for s in plan["sections"]}


def missing_sections(plan, guides):
    return [s for s in plan["sections"]
            if not guides.get(s["id"]) or guides[s["id"]].get("version") != buildguide.SECTION_VERSION]


def write_missing(student, idea, plan, title, mode, progress=None, only_ids=None):
    """Write every section guide that does not exist yet. progress(done, total, section) after each one.
    Returns a list of (section, error) for the ones that failed."""
    guides = load_guides(student, idea, plan)
    todo = [x for x in missing_sections(plan, guides) if only_ids is None or x["id"] in only_ids]
    failed = []
    for n, section in enumerate(todo, 1):
        try:
            buildguide.get_section(student, idea, plan, section, title, mode)
        except Exception as error:
            failed.append((section, str(error)[:200]))
        if progress:
            progress(n, len(todo), section)
    return failed


def _all_files(plan, guides):
    """(section, file) pairs in build order."""
    return [(s, f) for s in plan["sections"] for f in (guides.get(s["id"]) or {}).get("files", [])]


def code_bundle(student, idea, plan, guides, title):
    """The project as a ZIP. Returns bytes, or None when no section has any code."""
    pairs = _all_files(plan, guides)
    if not pairs:
        return None
    latest = {}
    for section, f in pairs:                         # a later section's full file replaces the earlier one
        latest[f["filename"]] = (section, f)
    lines = [f"# {title}", "", f"Built by {student['name']} ({student['roll_no']}).", "", f"> {NOT_TESTED}", ""]
    if plan.get("tech_stack"):
        lines += ["## What it uses", ""] + [f"- {x}" for x in plan["tech_stack"]] + [""]
    lines += ["## Files", ""] + [f"- `{name}`: {f['purpose']} (section {s['id']})" for name, (s, f) in latest.items()] + [""]
    lines += ["## Build and run, section by section", ""]
    for s in plan["sections"]:
        g = guides.get(s["id"])
        if not g:
            lines += [f"### Section {s['id']}: {s['title']}", "", "Open this section in Ideopal to get its guide and code.", ""]
            continue
        lines += [f"### Section {s['id']}: {s['title']}", ""]
        if g.get("setup_commands"):
            lines += ["Set up:", "", "```"] + g["setup_commands"] + ["```", ""]
        if g.get("files"):
            lines += ["Files: " + ", ".join(f"`{f['filename']}`" for f in g["files"]), ""]
        run = g.get("run") or {}
        if run.get("command"):
            lines += ["Run:", "", "```", run["command"], "```", ""]
            if run.get("expected_output"):
                lines += [f"You should see: {run['expected_output']}", ""]
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.md", "\n".join(lines))
        for name, (_, f) in latest.items():
            z.writestr(name, f["code"] + "\n")
    return out.getvalue()


# ---------------------------------------------------------------------------
# Word build manual
# ---------------------------------------------------------------------------
def _code(doc, text):
    from docx.shared import Pt
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Pt(10)
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(8.5)
    return p


def manual_docx(student, idea, plan, guides, title):
    from docx import Document
    from docx.shared import Pt
    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(f"Build manual: {title}", level=0)
    doc.add_paragraph(f"For {student['name']} ({student['roll_no']}). Project type: {plan.get('project_type', 'mixed')}.")
    doc.add_paragraph(NOT_TESTED)
    doc.add_heading("What you are building", level=1)
    doc.add_paragraph(plan["summary"])
    if plan.get("how_it_works"):
        doc.add_paragraph(plan["how_it_works"])
    doc.add_paragraph("Expected result: " + plan["expected_output"]["description"])
    if plan.get("tech_stack"):
        doc.add_heading("Tech stack", level=2)
        for x in plan["tech_stack"]:
            doc.add_paragraph(x, style="List Bullet")
    doc.add_heading("Parts and tools", level=1)
    if plan["materials"]:
        t = doc.add_table(rows=1, cols=4)
        t.style = "Light Grid Accent 1"
        for c, h in zip(t.rows[0].cells, ("Item", "Qty", "Approx. price each (Rs.)", "Used for")):
            c.text = h
        for m in plan["materials"]:
            cells = t.add_row().cells
            for c, v in zip(cells, (m["item"], m["quantity"], m["approx_cost_inr"], m["purpose"])):
                c.text = str(v)
    for label, items in (("Software", plan.get("software_tools")), ("Tools and equipment", plan.get("tools_needed")),
                         ("Safety", plan.get("safety_notes"))):
        if items:
            doc.add_heading(label, level=2)
            for x in items:
                doc.add_paragraph(x, style="List Bullet")
    for s in plan["sections"]:
        g = guides.get(s["id"])
        doc.add_heading(f"Section {s['id']}: {s['title']}", level=1)
        doc.add_paragraph(f"You will have: {s['goal']}")
        if not g:
            doc.add_paragraph("This section has not been written yet. Open it in Ideopal to get the guide.")
            continue
        if g.get("time_needed"):
            doc.add_paragraph(f"Time needed: {g['time_needed']}")
        for label, items in (("Get ready first", g.get("prepare")), ("Assembly tips", g.get("assembly_tips")),
                             ("Before you switch on power", g.get("before_power_on")),
                             ("Set up (run these commands)", g.get("setup_commands"))):
            if items:
                doc.add_heading(label, level=2)
                for x in items:
                    (_code(doc, x) if label.startswith("Set up") else doc.add_paragraph(x, style="List Bullet"))
        if g.get("connections"):
            doc.add_heading("Connections", level=2)
            t = doc.add_table(rows=1, cols=3)
            t.style = "Light Grid Accent 1"
            for c, h in zip(t.rows[0].cells, ("From", "To", "Note")):
                c.text = h
            for c in g["connections"]:
                for cell, v in zip(t.add_row().cells, (c["from"], c["to"], c["note"])):
                    cell.text = v
        doc.add_heading("Steps", level=2)
        for i, step in enumerate(g["steps"], 1):
            p = doc.add_paragraph()
            p.add_run(f"{i}. {step['do']} ").bold = True
            p.add_run(step.get("details", ""))
            if step.get("expect"):
                doc.add_paragraph("You should see: " + step["expect"]).paragraph_format.left_indent = Pt(14)
        for f in g.get("files", []):
            doc.add_heading(f"Code: {f['filename']}", level=2)
            if f["purpose"]:
                doc.add_paragraph(f["purpose"])
            _code(doc, f["code"])
            for e in f["explained"]:
                p = doc.add_paragraph(style="List Bullet")
                p.add_run(e["part"] + ": ").bold = True
                p.add_run(e["meaning"])
        run = g.get("run") or {}
        if run.get("command"):
            doc.add_heading("Run it", level=2)
            _code(doc, run["command"])
            if run.get("expected_output"):
                doc.add_paragraph("You should see: " + run["expected_output"])
        if g.get("measurements"):
            doc.add_heading("Measurements to take", level=2)
            t = doc.add_table(rows=1, cols=3)
            t.style = "Light Grid Accent 1"
            for c, h in zip(t.rows[0].cells, ("Measure", "How", "Expected")):
                c.text = h
            for m in g["measurements"]:
                for cell, v in zip(t.add_row().cells, (m["what"], m["how"], m["expected"])):
                    cell.text = v
        for label, items in (("Test it", g.get("test_procedure")), ("What you should see", g.get("check_output"))):
            if items:
                doc.add_heading(label, level=2)
                for x in items:
                    doc.add_paragraph(x, style="List Number" if label == "Test it" else "List Bullet")
        if g.get("if_stuck"):
            doc.add_heading("If you get stuck", level=2)
            for c in g["if_stuck"]:
                p = doc.add_paragraph(style="List Bullet")
                p.add_run(c["problem"] + ": ").bold = True
                p.add_run(c["fix"])
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
