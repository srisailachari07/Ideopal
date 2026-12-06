"""
buildguide.py - Stage 3: the project plan and the step-by-step build guide.

Four jobs:
    1. get_plan          - title options, materials, block diagram, expected output, list of build sections
    2. get_section       - the detailed guide for ONE section (learn first, steps, check, if stuck)
    3. make_section_test - multiple-choice test on that section (new questions every attempt)
    4. ask_help          - the "I'm stuck" helper

Like Stage 2, real results are saved; demo results (no API key) are never saved.
"""

import json

import categories
import config
import db
import diagrams
import foundation
import llm
import re

import verify

# =====================================================================
# 1. THE PROJECT PLAN
# =====================================================================
PLAN_SYSTEM = """You are Ideopal, a mentor for final-year B.Tech students in India.

Task: write the plan for ONE project so that a student can actually build it and get a working result.

Rules:
- Use plain, simple English. Short sentences. No jargon without a short explanation.
- Give exactly 3 title options: one clear and simple, one technical, one catchy.
- Materials: list real, easily available parts or software with quantity and an APPROXIMATE price in rupees for ONE
  unit, and where to buy (for example a local electronics market, an online store, or "free download").
  Students have a small budget: choose the cheapest suitable part that Indian student electronics stores commonly sell
  (compatible or clone boards are fine for learning). If a much cheaper part would do the same job, say so in
  budget_alternative; otherwise leave it empty.
  Prices must be what an Indian online electronics shop (Robocraze, ThinkRobotics, ElectronicsComp) charges today,
  GST included, for the cheapest suitable version. Do not guess low. If the student gave a budget, the whole
  materials list (price x quantity, added up) MUST stay inside that budget: pick cheaper parts or fewer parts until it does.
  For a software-only project, list the tools and libraries instead and use "0" or "free" for price.
- Do NOT invent exact part numbers, specifications or prices you are unsure of. Say "approximate" and keep it general.
- blocks and links describe the block diagram: 4 to 9 blocks, and links that show how data or power flows.
- tools_needed: the workshop tools and equipment the team will need (for example multimeter, soldering iron,
  laptop with a named software) as a short list. total_time: an honest estimate such as "10 to 14 weeks for a team of 3".
- extra_diagrams: 2 or 3 more diagrams as boxes (nodes) and arrows (edges), 4 to 9 boxes each, short labels:
  (1) a flow chart of how the project works from start to finish, (2) how the parts connect at block level,
  (3) how the final test or demo is set up. kind is one of: flow, blocks, hierarchy, cycle.
- expected_output says exactly what the student will see when the project works, and how to check it is correct.
- project_type: "software" (no hardware), "hardware" (mostly parts and wiring, with firmware), or "mixed".
- tech_stack: the exact languages, frameworks, libraries and boards to use, one per item with its job, for example
  "Python 3 - main language" or "ESP32 DevKit - microcontroller". Choose common, stable, free tools.
- file_structure: for software, mixed and firmware work, the files the finished project will contain: path and purpose,
  for example {"path": "app/main.py", "purpose": "starts the server"}. Use simple names. 4 to 14 files. Leave empty
  for a project with no code at all. Every section's code will use exactly these file names.
- The PROJECT CATEGORY rules in the request decide the size: how many sections, how long the whole build takes, and how deep it goes.
- sections: build sections in the order a student should build them (the number is in the category rules). Each section must end with
  something the student can see or measure working. The first section is set-up, the last is joining everything
  together and the final test.
- Respond ONLY with valid JSON in the shape given, with no extra text."""

PLAN_SHAPE = """{
  "title_options": ["clear title", "technical title", "catchy title"],
  "summary": "what the student will build and why it matters (3 to 4 simple sentences)",
  "how_it_works": "how the whole project works, in simple words (one short paragraph)",
  "materials": [
    {"item": "name", "quantity": "2", "approx_cost_inr": "250", "where_to_buy": "where", "purpose": "what it is for",
     "budget_alternative": "cheaper option, or empty"}
  ],
  "software_tools": ["tool name - what it is used for"],
  "project_type": "software | hardware | mixed",
  "tech_stack": ["Python 3 - main language"],
  "file_structure": [{"path": "app/main.py", "purpose": "what this file does"}],
  "tools_needed": ["workshop tool or equipment"],
  "total_time": "estimate for the whole build",
  "extra_diagrams": [
    {"title": "How the project works", "kind": "flow", "explain": "what to notice",
     "nodes": [{"id": "n1", "label": "Start"}, {"id": "n2", "label": "Read sensor"}],
     "edges": [{"from": "n1", "to": "n2", "label": ""}]}
  ],
  "blocks": [{"id": "b1", "label": "Sensor"}, {"id": "b2", "label": "Microcontroller"}],
  "links": [{"from": "b1", "to": "b2", "label": "analog signal"}],
  "expected_output": {
    "description": "what the finished project does and what you will see",
    "how_to_verify": ["a check the student can do 1", "a check 2"]
  },
  "sections": [{"title": "Section title", "goal": "what works at the end of this section"}],
  "safety_notes": ["safety or care point"],
  "upgrade_ideas": ["a simple upgrade that makes the project stand out"]
}"""


def safe_path(value):
    """A relative file path that is safe to put in a zip: no drive letters, no .., no leading slash. '' if unusable."""
    parts = [p.strip() for p in str(value or "").replace("\\", "/").split("/")]
    parts = [p for p in parts if p and p != "."]
    if not parts or any(p == ".." or ":" in p for p in parts):
        return ""
    return "/".join(parts)[:150]


def _text_list(value):
    return [str(x).strip() for x in value if str(x).strip()] if isinstance(value, list) else []


def validate_plan(data, category="major"):
    titles = _text_list(data.get("title_options"))
    if len(titles) < 3:
        raise ValueError("The plan needs 3 title options.")
    if not isinstance(data.get("summary"), str) or not data["summary"].strip():
        raise ValueError("The plan has no summary.")
    materials = []
    for m in data.get("materials") or []:
        if isinstance(m, dict) and str(m.get("item", "")).strip():
            materials.append({k: str(m.get(k, "")).strip() for k in
                              ("item", "quantity", "approx_cost_inr", "where_to_buy", "purpose", "budget_alternative")})
    if not materials:
        raise ValueError("The plan has no materials or tools list.")
    blocks = [b for b in data.get("blocks") or []
              if isinstance(b, dict) and str(b.get("id", "")).strip() and str(b.get("label", "")).strip()]
    if len(blocks) < 2:
        raise ValueError("The block diagram needs at least 2 blocks.")
    ids = {str(b["id"]) for b in blocks}
    links = [l for l in data.get("links") or []
             if isinstance(l, dict) and str(l.get("from")) in ids and str(l.get("to")) in ids]
    out = data.get("expected_output")
    if not isinstance(out, dict) or not str(out.get("description", "")).strip():
        raise ValueError("The plan has no expected output.")
    sections = []
    for i, s in enumerate(data.get("sections") or [], start=1):
        if isinstance(s, dict) and str(s.get("title", "")).strip():
            sections.append({"id": i, "title": str(s["title"]).strip(), "goal": str(s.get("goal", "")).strip()})
    low, high = (3, 8) if category == "minor" else (3, 10)
    if not (low <= len(sections) <= high):
        raise ValueError(f"The plan needs between {low} and {high} build sections.")
    return {
        "title_options": titles[:3],
        "summary": data["summary"].strip(),
        "how_it_works": str(data.get("how_it_works", "")).strip(),
        "materials": materials,
        "software_tools": _text_list(data.get("software_tools")),
        "project_type": str(data.get("project_type", "mixed")).strip().lower()
        if str(data.get("project_type", "")).strip().lower() in ("software", "hardware", "mixed") else "mixed",
        "tech_stack": _text_list(data.get("tech_stack")),
        "file_structure": [{"path": safe_path(f.get("path")), "purpose": str(f.get("purpose", "")).strip()}
                           for f in data.get("file_structure") or []
                           if isinstance(f, dict) and safe_path(f.get("path"))],
        "tools_needed": _text_list(data.get("tools_needed")),
        "total_time": str(data.get("total_time", "")).strip(),
        "category": category,
        "extra_diagrams": [d for d in (diagrams.clean_diagram(x) for x in data.get("extra_diagrams") or []) if d],
        "blocks": [{"id": str(b["id"]), "label": str(b["label"]).strip()} for b in blocks],
        "links": [{"from": str(l["from"]), "to": str(l["to"]), "label": str(l.get("label", "")).strip()} for l in links],
        "expected_output": {"description": str(out["description"]).strip(),
                            "how_to_verify": _text_list(out.get("how_to_verify"))},
        "sections": sections,
        "safety_notes": _text_list(data.get("safety_notes")),
        "upgrade_ideas": _text_list(data.get("upgrade_ideas")),
    }


def diagram_dot(plan):
    """Turn the blocks and links into Graphviz text. The app draws it with st.graphviz_chart."""
    return diagrams.dot(plan["blocks"], plan["links"], "LR")


def demo_plan(idea):
    return {
        "title_options": [f"{idea['title']} (clear title)", f"{idea['title']}: a technical approach",
                          f"Smart {idea['title']}"],
        "summary": "This is a sample plan shown because no API key is set. Real plans are written for your chosen project.",
        "how_it_works": "Sample explanation of how the project works.",
        "materials": [{"item": "Sample part A", "quantity": "1", "approx_cost_inr": "300",
                       "where_to_buy": "Local electronics market", "purpose": "Sample purpose"},
                      {"item": "Sample part B", "quantity": "2", "approx_cost_inr": "100",
                       "where_to_buy": "Online store", "purpose": "Sample purpose"}],
        "software_tools": ["Sample IDE - to write code"],
        "tools_needed": ["Sample tool (for example a multimeter)"],
        "total_time": "Sample: 8 to 10 weeks",
        "extra_diagrams": [{"title": "Sample flow chart", "kind": "flow", "explain": "Sample: follow the arrows.",
                            "nodes": [{"id": "a", "label": "Start"}, {"id": "b", "label": "Read input"},
                                      {"id": "c", "label": "Show output"}],
                            "edges": [{"from": "a", "to": "b", "label": ""}, {"from": "b", "to": "c", "label": ""}]}],
        "blocks": [{"id": "b1", "label": "Input"}, {"id": "b2", "label": "Processing"}, {"id": "b3", "label": "Output"}],
        "links": [{"from": "b1", "to": "b2", "label": "data"}, {"from": "b2", "to": "b3", "label": "result"}],
        "expected_output": {"description": "Sample: the output shows on the screen.",
                            "how_to_verify": ["Sample check 1", "Sample check 2"]},
        "sections": [{"id": i, "title": f"Demo section {i}: {n}", "goal": "Sample goal"}
                     for i, n in enumerate(["Set up", "Build the input", "Build the output", "Join and test"], start=1)],
        "safety_notes": ["Sample safety note"],
        "upgrade_ideas": ["Sample upgrade idea"],
    }


def plan_key(idea):
    return idea["title"]


def get_plan(student, idea):
    """Return (plan, mode, chosen_title). mode is 'saved', 'live' or 'demo'."""
    saved, chosen = db.load_plan(student["id"], plan_key(idea))
    if saved:
        saved.setdefault("category", categories.of(idea))
        return saved, "saved", chosen
    category = categories.of(idea)
    user = (categories.plan_rules(category, idea.get("study_year", "")) + "\n\n" +
            f"Branch: {student['branch']}\nDomain: {student['domain']}\n"
            f"Project idea: {idea['title']}\nProblem it solves: {idea.get('problem', '')}\n"
            f"Key components: {', '.join(idea.get('key_components', []))}\n"
            f"Expected outcome: {idea.get('outcome', '')}\n"
            + (f"Student's budget for the whole project: {idea['budget_choice']}\n" if idea.get("budget_choice") else "")
            + f"\nReturn JSON in exactly this shape:\n{PLAN_SHAPE}")
    try:
        data = llm.ask_json(PLAN_SYSTEM, user, lambda d: validate_plan(d, category), max_tokens=5000)
    except llm.NoApiKey:
        return dict(demo_plan(idea), category=category), "demo", None
    db.save_plan(student["id"], plan_key(idea), data)
    return data, "live", None


EXTRA_SYSTEM = """You are Ideopal, a mentor for final-year B.Tech students in India.

Task: draw 2 or 3 diagrams for a project plan, as boxes (nodes) and arrows (edges), 4 to 9 boxes each, short labels:
(1) a flow chart of how the project works from start to finish, (2) how the parts connect at block level,
(3) how the final test or demo is set up. kind is one of: flow, blocks, hierarchy, cycle.
Use plain, simple English. Do not invent part numbers. Respond ONLY with valid JSON in the shape given."""


def validate_extra(data):
    found = [d for d in (diagrams.clean_diagram(x) for x in data.get("extra_diagrams") or []) if d]
    if not found:
        raise ValueError("No usable diagrams.")
    return found


def add_extra_diagrams(student, idea, plan):
    """Older plans have no extra diagrams. Add them without changing the sections or any progress."""
    user = (_plan_context(student, idea, plan, None) + "\n\nReturn JSON in exactly this shape:\n"
            '{"extra_diagrams": [{"title": "...", "kind": "flow", "explain": "...", '
            '"nodes": [{"id": "n1", "label": "..."}], "edges": [{"from": "n1", "to": "n2", "label": ""}]}]}')
    found = llm.ask_json(EXTRA_SYSTEM, user, validate_extra, max_tokens=3000)
    plan = dict(plan, extra_diagrams=found)
    db.update_plan(student["id"], plan_key(idea), plan)
    return plan


def roadmap(plan):
    """A diagram of the build order, made from the section list (no AI needed)."""
    nodes = [{"id": f"s{s['id']}", "label": f"{s['id']}. {s['title']}"} for s in plan["sections"]]
    edges = [{"from": nodes[i]["id"], "to": nodes[i + 1]["id"], "label": ""} for i in range(len(nodes) - 1)]
    return {"title": "Build roadmap: the order of the sections", "kind": "flow",
            "explain": "Build in this order. Each section gives you something that works before you move on.",
            "nodes": nodes, "edges": edges}


def build_track(idea, mode):
    """Section test results are kept apart for demo and real content, and for each project."""
    return f"build-demo:{idea['title']}" if mode == "demo" else f"build:{idea['title']}"


# =====================================================================
# 2. ONE BUILD SECTION
# =====================================================================
SECTION_VERSION = 4   # raised when the guide format gains something new; older saved guides are written again

SECTION_SYSTEM = """You are Ideopal, a mentor for final-year B.Tech students in India.

Task: write the build guide for ONE section of a project, for a student who has never built it before.
Make it so clear that a student with weak basics can follow it alone, without asking anyone.

Rules:
- Use plain, simple English. One action per step. Short sentences. Explain every technical word the first time.
- time_needed: how long this section takes. prepare: 3 to 6 things to have ready before starting (parts, tools,
  software installed, files downloaded).
- learn_first: 2 to 4 short concepts the student needs for THIS section only, each explained in 2 to 3 simple sentences.
- THE STUDENT IS A BEGINNER ON A WINDOWS LAPTOP. Never assume anything is already installed or known. Never say "set up
  the environment" or "configure the database" without the exact clicks or commands. Name the real folder, window and menu.
- install: EVERY software tool, library, driver or board support package that this section needs and that an earlier section
  did not already install (the first section installs the basics: for example Python, VS Code, Git, a project folder and a
  virtual environment). For each one give: name; why (one short sentence: what it is used for here); steps (3 to 6 numbered
  actions for Windows, starting with the official download page by NAME of the site, then each click: which installer, which
  options to tick such as "Add Python to PATH", which button to press, and when to restart); check (the exact command or action
  that proves it works, for example "python --version"); expected (the exact output, for example "Python 3.12.x"); if_fails (the
  most common error and its fix). Leave install empty only if the section really needs nothing new.
- steps: 8 to 14 numbered actions in the exact order to do them, so small that a first-year student can follow each one.
  Each step has:
  do (the action in one sentence), where (the window or app to be in: for example "PowerShell", "VS Code terminal",
  "Arduino IDE", "your browser", "File Explorer"), command (the exact text to type or paste, or empty if the step is clicking or
  looking; never put several unrelated commands in one step), details (HOW to do it, in 1 to 3 sentences: which menu to click,
  which folder, which wire goes where, what to look at), expect (what the student should see right after this step, so they
  know it worked, quoting the real message when there is one), why (a short reason) and screenshot (empty for most steps; for the
  2 to 4 steps whose result proves the work, say exactly what to capture, for example "the terminal showing Uvicorn running on
  http://127.0.0.1:8000"). The last screenshot step is the section's final output.
- connections: for hardware, a table of the connections to make: from (part and pin or terminal), to, and a note.
  Use real pin names only when you are sure of them for a common board. If you are not sure, write "see your
  board's pinout" in the note. For software-only sections leave it empty.
- If you are not sure of an exact pin number, value or setting, tell the student to check their own board's
  pinout or datasheet. Never invent specifications.
- THE STUDENT MUST BE ABLE TO BUILD THE WHOLE PROJECT FROM THESE GUIDES, SO GIVE THE REAL CODE:
  * files: every code, firmware or config file this section needs, each COMPLETE and ready to copy and run. Write the whole
    file every time. Never use "...", "rest of the code", "add your code here" or "similar to before". If a file already
    exists from an earlier section, give the full updated file. Use exactly the file names from the project's file
    structure. Add short comments for beginners. Include all imports, setup and error handling the code needs.
    Use only common, stable library functions you are sure exist. If you are unsure of a library call, use the simplest
    documented form. Each file has: filename, language, purpose (one sentence), code, and explained (3 to 8 parts, each
    a line or block and what it does in simple words).
  * setup_commands: the exact commands to install what this section needs (for example pip install, npm install, library
    installation in the Arduino IDE written as a plain instruction). Empty if nothing new is needed.
  * run: command (the exact command to run or upload and run) and expected_output (the exact text or result the student
    should see, so they know it works).
  * Software sections: files are the heart of the guide, so give all of them, even if long.
  * Hardware sections: write it like a lab manual. assembly_tips: how to place, solder or mount the parts safely.
    connections: every wire of every part used in this section (if the section adds no new wiring, say so in assembly_tips),
    with pin names only when you are sure. before_power_on: what to check with a multimeter or by
    eye. measurements: 2 to 5 readings to take, each with what to measure, how, and the value or range to expect (say
    "about" when it varies). The firmware goes in files, complete, with the upload steps in steps and setup_commands.
  * A section that needs no code at all (for example a mechanical assembly or a report) may leave files empty.
- test_procedure: 3 to 6 numbered actions to prove the section works, with what to expect at each one.
- check_output: 2 to 4 things the student should see or measure when the section works.
- if_stuck: 3 to 5 likely problems, each with a simple fix.
- before_power_on: for hardware sections, 2 to 4 things to check before switching on power. For software, an empty list.
- recap: 3 to 5 short bullets of what the student built and learned.
- diagram: one simple diagram of what this section builds, as boxes (nodes) and arrows (edges): 4 to 8 nodes, short labels.
  For hardware show the parts and how signals or power flow between them. Do not try to draw exact pin wiring.
  kind is one of: flow, blocks, hierarchy, cycle. explain says what to notice, in 2 sentences.
- video_searches: 2 or 3 plain-English phrases a student could type into YouTube to learn this section's work
  (for example "ESP32 soil moisture sensor reading tutorial"). Do not write web addresses.
- Respond ONLY with valid JSON in the shape given, with no extra text."""

SECTION_SHAPE = """{
  "why": "why this section matters (1 to 2 sentences)",
  "time_needed": "for example 2 to 3 hours",
  "prepare": ["have this ready 1", "have this ready 2"],
  "you_need": ["item 1", "item 2"],
  "learn_first": [{"concept": "name", "explain": "simple explanation"}],
  "install": [{"name": "Python 3.12", "why": "runs the project code", "steps": ["Open python.org/downloads in your browser", "Click Download Python", "Run the installer and TICK Add python.exe to PATH", "Click Install Now, then Close"],
               "check": "python --version", "expected": "Python 3.12.x", "if_fails": "'python' is not recognized: reinstall and tick Add to PATH"}],
  "steps": [{"do": "one clear action", "where": "PowerShell", "command": "python --version", "details": "how to do it", "expect": "what you should see", "why": "short reason", "screenshot": "what to capture, or empty"}],
  "connections": [{"from": "Sensor VCC", "to": "3.3V pin", "note": "power"}],
  "assembly_tips": ["hardware only: how to place, solder or mount safely"],
  "setup_commands": ["pip install flask"],
  "files": [{"filename": "app/main.py", "language": "python", "purpose": "what this file does",
             "code": "the COMPLETE file, from the first line to the last",
             "explained": [{"part": "the line or block", "meaning": "what it does, in simple words"}]}],
  "run": {"command": "python app/main.py", "expected_output": "what the student should see"},
  "measurements": [{"what": "voltage at the sensor VCC pin", "how": "multimeter on DC volts, red probe on VCC", "expected": "about 3.3 V"}],
  "test_procedure": ["test action and what to expect"],
  "check_output": ["what you should see 1", "what you should see 2"],
  "if_stuck": [{"problem": "what goes wrong", "fix": "how to fix it"}],
  "before_power_on": ["check 1"],
  "recap": ["what you built or learned"],
  "diagram": {"title": "what this section builds", "kind": "blocks", "explain": "what to notice",
              "nodes": [{"id": "n1", "label": "Sensor"}, {"id": "n2", "label": "Board"}],
              "edges": [{"from": "n1", "to": "n2", "label": "signal"}]},
  "video_searches": ["phrase 1", "phrase 2"]
}"""


INCOMPLETE = re.compile(r"^\s*(#|//|/\*|\*)?\s*(\.\.\.|…)\s*$|rest of (the|your) code|add your (code|logic) here|same as (before|above)|code (goes|here)|\bTODO\b: *implement",
                        re.I | re.M)


def clean_files(value):
    """Code files from the model. A file that is cut short or only a sketch is rejected so the guide is written again."""
    out = []
    for f in value or []:
        if not isinstance(f, dict):
            continue
        code = str(f.get("code", "") or "").strip("\n")
        name = safe_path(f.get("filename"))
        if not code.strip() or not name:
            continue
        if INCOMPLETE.search(code):
            raise ValueError(f"The file {name} is not complete.")
        explained = [{"part": str(c.get("part", "")).strip(), "meaning": str(c.get("meaning", "")).strip()}
                     for c in f.get("explained") or [] if isinstance(c, dict) and str(c.get("part", "")).strip()]
        out.append({"filename": name, "language": str(f.get("language", "") or "").strip().lower() or "text",
                    "purpose": str(f.get("purpose", "")).strip(), "code": code, "explained": explained})
    return out


def validate_section(data):
    steps = []
    for s in data.get("steps") or []:
        if isinstance(s, dict) and str(s.get("do", "")).strip():
            steps.append({k: str(s.get(k, "") or "").strip() for k in ("do", "where", "command", "details", "expect", "why",
                                                                      "screenshot")})
    if len(steps) < 5:
        raise ValueError("The section needs at least 5 steps (6 to 14 is expected).")
    checks = _text_list(data.get("check_output"))
    if not checks:
        raise ValueError("The section needs at least one output check.")
    learn = [{"concept": str(c.get("concept", "")).strip(), "explain": str(c.get("explain", "")).strip()}
             for c in data.get("learn_first") or [] if isinstance(c, dict) and str(c.get("concept", "")).strip()]
    stuck = [{"problem": str(c.get("problem", "")).strip(), "fix": str(c.get("fix", "")).strip()}
             for c in data.get("if_stuck") or [] if isinstance(c, dict) and str(c.get("problem", "")).strip()]
    links = [{k: str(c.get(k, "")).strip() for k in ("from", "to", "note")}
             for c in data.get("connections") or [] if isinstance(c, dict) and str(c.get("from", "")).strip()]
    files = clean_files(data.get("files"))
    if not files and str(data.get("code", "") or "").strip():          # an older style single example
        files = clean_files([{"filename": "main." + {"python": "py", "c": "c"}.get(str(data.get("code_language")).lower(), "txt"),
                              "language": data.get("code_language"), "code": data.get("code"),
                              "explained": data.get("code_explained")}])
    explained = [e for f in files for e in f["explained"]]
    run = data.get("run") if isinstance(data.get("run"), dict) else {}
    measures = [{k: str(c.get(k, "")).strip() for k in ("what", "how", "expected")}
                for c in data.get("measurements") or [] if isinstance(c, dict) and str(c.get("what", "")).strip()]
    install = []
    for t in data.get("install") or []:
        if isinstance(t, dict) and str(t.get("name", "")).strip() and _text_list(t.get("steps")):
            install.append({"name": str(t["name"]).strip(), "why": str(t.get("why", "") or "").strip(),
                            "steps": _text_list(t.get("steps")), "check": str(t.get("check", "") or "").strip(),
                            "expected": str(t.get("expected", "") or "").strip(),
                            "if_fails": str(t.get("if_fails", "") or "").strip()})
    return {"version": SECTION_VERSION, "install": install, "files": files,
            "assembly_tips": _text_list(data.get("assembly_tips")), "setup_commands": _text_list(data.get("setup_commands")),
            "run": {"command": str(run.get("command", "")).strip(), "expected_output": str(run.get("expected_output", "")).strip()},
            "measurements": measures, "why": str(data.get("why", "")).strip(),
            "time_needed": str(data.get("time_needed", "")).strip(), "prepare": _text_list(data.get("prepare")),
            "you_need": _text_list(data.get("you_need")),
            "learn_first": learn, "steps": steps, "connections": links,
            "code_language": files[0]["language"] if files else "none",
            "code": "\n\n".join(f"# ----- {f['filename']} -----\n{f['code']}" if len(files) > 1 else f["code"] for f in files),
            "code_explained": explained,
            "test_procedure": _text_list(data.get("test_procedure")),
            "check_output": checks, "if_stuck": stuck,
            "before_power_on": _text_list(data.get("before_power_on")),
            "recap": _text_list(data.get("recap")),
            "diagram": diagrams.clean_diagram(data.get("diagram")),
            "video_searches": _text_list(data.get("video_searches"))[:3]}


def demo_section(section):
    return {"version": SECTION_VERSION, "why": "Sample reason, shown because no API key is set.",
            "time_needed": "Sample: 2 hours", "prepare": ["Sample thing to have ready"],
            "you_need": ["Sample item"],
            "learn_first": [{"concept": "Sample concept", "explain": "Sample explanation."}],
            "install": [{"name": "Sample tool", "why": "Sample reason", "steps": ["Sample install step 1", "Sample install step 2"],
                         "check": "sample --version", "expected": "Sample 1.0", "if_fails": "Sample fix"}],
            "steps": [{"do": f"Sample step {i}", "where": "PowerShell", "command": "echo sample", "details": "Sample details of how to do it.",
                       "expect": "Sample: what you should see.", "why": "Sample reason",
                       "screenshot": "Sample: capture the result" if i == 4 else ""} for i in range(1, 5)],
            "connections": [{"from": "Sample part pin", "to": "Sample board pin", "note": "see your board's pinout"}],
            "files": [{"filename": "main.py", "language": "python", "purpose": "Sample file (demo mode)",
                       "code": "print('Sample code. A real, complete file appears when an API key is set.')",
                       "explained": [{"part": "print(...)", "meaning": "shows a message on the screen"}]}],
            "assembly_tips": [], "setup_commands": [], "measurements": [],
            "run": {"command": "python main.py", "expected_output": "Sample code. A real, complete file appears..."},
            "code_language": "python", "code": "print('Sample code. A real, complete file appears when an API key is set.')",
            "code_explained": [{"part": "print(...)", "meaning": "shows a message on the screen"}],
            "test_procedure": ["Sample test action and what to expect"],
            "check_output": ["Sample output check 1", "Sample output check 2"],
            "if_stuck": [{"problem": "Sample problem", "fix": "Sample fix"}],
            "before_power_on": [], "recap": ["Sample recap point"],
            "diagram": {"title": "Sample diagram", "kind": "blocks", "explain": "Sample: follow the arrows.",
                        "nodes": [{"id": "a", "label": "Input"}, {"id": "b", "label": "Board"},
                                  {"id": "c", "label": "Output"}],
                        "edges": [{"from": "a", "to": "b", "label": "signal"}, {"from": "b", "to": "c", "label": "result"}]},
            "video_searches": [f"{section['title']} tutorial"]}


def _plan_context(student, idea, plan, title):
    return (f"Project title: {title or idea['title']}\nBranch: {student['branch']}\nDomain: {student['domain']}\n"
            f"Project summary: {plan['summary']}\n"
            f"Materials: {', '.join(m['item'] for m in plan['materials'])}\n"
            f"All sections in order: " + "; ".join(f"{s['id']}. {s['title']}" for s in plan["sections"]) +
            f"\nProject type: {plan.get('project_type', 'mixed')}"
            + (f"\nTech stack: {'; '.join(plan['tech_stack'])}" if plan.get("tech_stack") else "")
            + ("\nFile structure (use exactly these names): " +
               "; ".join(f"{f['path']} ({f['purpose']})" for f in plan["file_structure"]) if plan.get("file_structure") else ""))


def get_section(student, idea, plan, section, title=None, mode="live"):
    """Return (guide, mode)."""
    if mode == "demo":
        return demo_section(section), "demo"
    saved = db.load_section(student["id"], plan_key(idea), section["id"])
    if saved and saved.get("version") == SECTION_VERSION:
        return saved, "saved"            # an older, shorter guide is written again with the full detail
    earlier = []
    for s in plan["sections"]:
        if s["id"] >= section["id"]:
            break
        g = db.load_section(student["id"], plan_key(idea), s["id"])
        if g and g.get("files"):
            earlier.append(f"Section {s['id']}: " + ", ".join(f["filename"] for f in g["files"]))
    user = (_plan_context(student, idea, plan, title) +
            ("\n\nFiles already written in earlier sections (give the FULL updated file if this section changes one):\n"
             + "\n".join(earlier) if earlier else "") +
            f"\n\nWrite the guide for section {section['id']}: {section['title']}\n"
            f"Goal of this section: {section['goal']}\n\n"
            f"Return JSON in exactly this shape:\n{SECTION_SHAPE}")
    try:
        data = llm.ask_json(SECTION_SYSTEM, user, validate_section, max_tokens=16000, retries=2)
    except llm.NoApiKey:
        return demo_section(section), "demo"
    db.save_section(student["id"], plan_key(idea), section["id"], data)
    return data, "live"


# =====================================================================
# 3. SECTION TEST
# =====================================================================
SECTION_TEST_SYSTEM = foundation.TEST_SYSTEM + """
- Include some questions that apply the idea to THIS project (what to do, what a reading means, why a step is done),
  not only definitions.""" + foundation.DIAGRAM_RULE


def make_section_test(student, idea, plan, section, guide, title=None, n=None):
    """Return (questions, mode). New questions every time."""
    n = n or config.TEST_QUESTIONS
    learn = "\n".join(f"- {c['concept']}: {c['explain']}" for c in guide["learn_first"])
    steps = "\n".join(f"{i}. {s['do']} ({s['why']})" for i, s in enumerate(guide["steps"], start=1))
    user = (_plan_context(student, idea, plan, title) +
            f"\n\nSection {section['id']}: {section['title']}\nNumber of questions: {n}\n\n"
            f"What the student learned first:\n{learn}\n\nSteps the student followed:\n{steps}\n\n"
            f"Expected output: {'; '.join(guide['check_output'])}\n\n"
            f"Return JSON in exactly this shape:\n{foundation.TEST_SHAPE}")
    try:
        questions = llm.ask_json(SECTION_TEST_SYSTEM, user, foundation.make_validate_test(n), max_tokens=4000)
    except llm.NoApiKey:
        return foundation.demo_test(n), "demo"
    questions = foundation.filter_blocked(verify.check_questions(questions)[0])
    return questions, "live"


# =====================================================================
# 4. "I'M STUCK" HELPER
# =====================================================================
HELP_SYSTEM = """You are Ideopal, helping a final-year B.Tech student who is stuck while building a project.

Rules:
- Use plain, simple English and short sentences.
- First give the 2 or 3 most likely causes, then one thing to try for each, in the order to try them.
- If you need more information, end with ONE short question (for example, what the Serial Monitor shows).
- Never invent part numbers, pin numbers or specifications. If unsure, tell the student to check their own datasheet.
- Do not write the whole project for the student. Guide them to fix it themselves.
- Keep the answer under 200 words."""


def ask_help(student, idea, plan, section, guide, question, title=None):
    """Return the helper's answer as text."""
    user = (_plan_context(student, idea, plan, title) +
            f"\n\nThe student is on section {section['id']}: {section['title']}\n"
            f"Steps of this section: " + " | ".join(s["do"] for s in guide["steps"]) +
            f"\n\nThe student says:\n{question.strip()}")
    try:
        return llm.ask_text(HELP_SYSTEM, user, max_tokens=800, json_mode=False).strip()
    except llm.NoApiKey:
        return ("Demo mode: no API key is set, so I cannot answer real questions. "
                "Add a Google or Claude key and ask again.")
