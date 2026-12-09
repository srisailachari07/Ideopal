"""Diagrams in the book and paper: drawn without Graphviz, in every chapter, with the student's screenshots."""
import io
import zipfile

import pytest
from PIL import Image

import buildguide
import docexport
import figures
import llm
import reports

IDEA = {"title": "Smart Water Monitor", "problem": "Tanks overflow unnoticed", "outcome": "Alerts on a phone"}
DETAILS = dict(reports.DEFAULT_DETAILS)
STUDENT = {"name": "S", "roll_no": "1"}


def _plan():
    plan = buildguide.demo_plan(IDEA)
    plan["sections"] = [{"id": i, "title": f"Section {i}: Part {i}", "goal": "g"} for i in range(1, 6)]
    plan["upgrade_ideas"] = ["Solar power", "Mobile app"]
    plan["expected_output"] = {"description": "Alert when level is high", "how_to_verify": ["Reading matches ruler", "Alert in 5 s"]}
    return plan


def _book(plan, with_ai=True):
    book = {"abstract": "a", "references": [], "chapters": [
        {"title": t, "sections": [{"heading": h, "paragraphs": ["Text."]} for h, _ in subs]}
        for t, subs in reports.chapter_outline(plan)]}
    if with_ai:
        book["diagrams"] = [{"chapter": "design", "title": "Data flow", "kind": "flow", "explain": "x",
                             "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                             "edges": [{"from": "a", "to": "b", "label": "data"}]}]
    return book


def _shot():
    b = io.BytesIO()
    Image.new("RGB", (900, 500), "#cde").save(b, "PNG")
    return b.getvalue()


def _images(data):
    return [n for n in zipfile.ZipFile(io.BytesIO(data)).namelist() if "media/" in n]


def test_renderer_draws_chains_loops_and_wide_diagrams():
    chain = {"nodes": [{"id": str(i), "label": f"Step {i}"} for i in range(9)], "kind": "flow",
             "edges": [{"from": str(i), "to": str(i + 1), "label": ""} for i in range(8)]}
    loop = {"nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}, {"id": "c", "label": "C"}], "kind": "cycle",
            "edges": [{"from": "a", "to": "b", "label": "x"}, {"from": "b", "to": "c", "label": ""}, {"from": "c", "to": "a", "label": ""}]}
    wide = {"nodes": [{"id": "h", "label": "Hub"}] + [{"id": f"s{i}", "label": f"Sensor number {i}"} for i in range(8)],
            "kind": "hierarchy", "edges": [{"from": "h", "to": f"s{i}", "label": ""} for i in range(8)]}
    for d in (chain, loop, wide):
        for narrow in (False, True):
            png = figures.render_png(d, narrow=narrow)
            w, h = figures.png_size(png)
            assert png[:4] == b"\x89PNG" and 100 < w <= 1700 and h > 50


def test_every_chapter_gets_a_picture_without_graphviz(monkeypatch):
    monkeypatch.setattr(docexport.shutil, "which", lambda name: None)         # no Graphviz on this computer
    plan = _plan()
    book = _book(plan, with_ai=False)
    layout = figures.book_layout(book, plan, IDEA, {}, {})
    for n, ch in enumerate(book["chapters"], 1):
        slot = layout["chapters"][n]
        count = sum(len(v) for v in slot["after"].values()) + len(slot["end"])
        assert count >= 1, f"Chapter {n} {ch['title']} has no figure"
    data = docexport.book_docx(book, STUDENT, DETAILS, plan, IDEA["title"], IDEA, {}, {})
    assert len(_images(data)) >= 6


def test_screenshots_and_ai_diagrams_are_placed_with_numbers():
    plan = _plan()
    book = _book(plan)
    evidence = {1: {"data": _shot(), "note": "Terminal output"}, 3: {"data": _shot(), "note": "Dashboard"}}
    layout = figures.book_layout(book, plan, IDEA, {}, evidence)
    labels = dict((l, c) for l, c in layout["list"])
    assert "Data flow" in labels.values()
    assert any("Output of" in c for c in labels.values()) and any("Final output" in c for c in labels.values())
    assert layout["missing"] == ["Part 2", "Part 4", "Part 5"]
    assert all(l.startswith(("Figure", "Table")) and "." in l for l in labels)
    data = docexport.book_docx(book, STUDENT, DETAILS, plan, IDEA["title"], IDEA, {}, evidence)
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    assert "Figure 5.2" in xml and "STUDENT" not in xml


def test_paper_has_figures_and_the_students_screenshot():
    plan = _plan()
    paper = reports.demo_paper("Smart Water Monitor")
    plain = docexport.paper_docx(paper, STUDENT, DETAILS, plan, {})
    with_shot = docexport.paper_docx(paper, STUDENT, DETAILS, plan, {5: {"data": _shot(), "note": "out"}})
    assert len(_images(plain)) >= 2 and len(_images(with_shot)) >= 3


def test_outline_does_not_repeat_the_section_word():
    plan = _plan()
    heads = [h for t, subs in reports.chapter_outline(plan) if t == "Implementation" for h, _ in subs]
    assert heads[0] == "Section 1: Part 1"


def test_book_diagrams_are_checked():
    ok = {"diagrams": [{"chapter": c, "title": c, "kind": "flow", "explain": "x",
                        "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
                        "edges": [{"from": "a", "to": "b", "label": ""}]} for c in ("design", "results", "literature")]
          + [{"chapter": "nonsense", "nodes": [], "edges": []}]}
    assert len(figures.validate_book_diagrams(ok)) == 3
    with pytest.raises(ValueError):
        figures.validate_book_diagrams({"diagrams": ok["diagrams"][:1]})


def test_section_guide_keeps_install_steps_and_screenshot_hints():
    guide = buildguide.demo_section({"id": 1, "title": "Set up"})
    data = {k: v for k, v in guide.items()}
    data["steps"] = [dict(s, where="PowerShell", command="python --version", screenshot="the version number")
                     for s in guide["steps"]] + [dict(guide["steps"][0])]
    clean = buildguide.validate_section(data)
    assert clean["install"][0]["check"] and clean["steps"][0]["command"] == "python --version"
    assert clean["steps"][0]["screenshot"] and clean["version"] == buildguide.SECTION_VERSION


def test_json_with_small_mistakes_is_repaired():
    assert llm.extract_json('x {"a": [1, 2,],\n "b": "line\nbreak",\n // c\n c: 3,\n} y') == {"a": [1, 2], "b": "line\nbreak", "c": 3}


def _docx_xml(data):
    return zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()


def test_table_of_contents_is_filled_in_with_pages():
    plan = _plan()
    book = _book(plan)
    data = docexport.book_docx(book, STUDENT, DETAILS, plan, IDEA["title"], IDEA, {}, {})
    xml = _docx_xml(data)
    assert "Right-click and choose Update field" not in xml
    assert 'TOC \\o "1-2"' in xml and "CHAPTER 3: SYSTEM DESIGN" in xml and "3.2 Block diagram description" in xml
    assert xml.count('w:fldCharType="begin"') >= 1 and xml.count('w:fldCharType="end"') >= 1
    pages = docexport._estimate_pages(book, figures.book_layout(book, plan, IDEA, {}, {}), plan, {}, 12, 1.5)
    chapters = [p for lvl, t, p in pages["toc"] if lvl == 1 and t.startswith("CHAPTER")]
    assert chapters == sorted(chapters) and chapters[0] == 1 and len(chapters) == 7
    assert "Figure 1.1" in pages["figures"] and pages["figures"]["Figure 1.1"] >= 1


def test_results_table_uses_the_students_evidence_and_scores():
    plan = _plan()
    book = _book(plan)
    evidence = {1: {"data": _shot(), "note": "Server running", "review": {"seen": "A terminal shows Uvicorn running."}}}
    observed = {1: {"note": "Level read 12 cm", "score": 90}, 2: {"note": "", "score": None}}
    layout = figures.book_layout(book, plan, IDEA, {}, evidence, observed)
    table = next(it for slot in layout["chapters"].values() for its in list(slot["after"].values()) + [slot["end"]]
                 for it in its if it["type"] == "table" and it["title"].startswith("Summary of the results"))
    row1, row2 = table["rows"][0], table["rows"][1]
    assert "Level read 12 cm" in row1[2] and "Uvicorn" in row1[2] and row1[3] == "90%" and row1[4].startswith("Figure 5.")
    assert "STUDENT" not in row2[2] and row2[2] and row2[3] == "-" and row2[4] == "-"


def test_facts_carry_the_evidence_into_the_ai_prompt():
    plan = _plan()
    evidence = {1: {"note": "Server running", "answers": ["I changed the port because 8000 was busy."],
                    "review": {"seen": "A terminal shows Uvicorn running.", "matches": ["server started"], "missing": [],
                               "questions": ["Why did you pick that port?"]}}}
    facts = reports.project_facts({"branch": "ECE", "domain": "IoT"}, IDEA, plan, IDEA["title"], {}, evidence, {1: 85})
    assert "Uvicorn running" in facts and "I changed the port" in facts and "85 percent" in facts
    assert "Why did you pick that port?" in facts


def test_only_the_results_chapter_is_rewritten(monkeypatch):
    plan = _plan()
    book = _book(plan)
    seen = []

    def fake(system, user, validate, max_tokens=3000, retries=1):
        heads = [l[2:].split(":")[0] for l in user.split("Chapter 6")[-1].splitlines() if l.startswith("- ")]
        seen.append(heads)
        para = "Evidence based text about what the pictures show. " * 12
        return validate({"sections": [{"heading": h, "paragraphs": [para, para, para]} for h in heads]})
    monkeypatch.setattr(llm, "ask_json", fake)
    new = reports.rewrite_results(book, "facts", plan)
    old_chapters = {c["title"]: c for c in book["chapters"]}
    for c in new["chapters"]:
        if c["title"] == "Results and Discussion":
            assert c["sections"][0]["paragraphs"][0].startswith("Evidence based text")
        else:
            assert c is old_chapters[c["title"]]
    assert sum(len(h) for h in seen) == 7


def test_best_scores_per_section():
    import db
    sid = db.get_or_create_student("Asha", "R1")["id"]
    db.save_attempt(sid, "build:x", 1, [], [], 60, False)
    db.save_attempt(sid, "build:x", 1, [], [], 85, True)
    assert db.best_scores(sid, "build:x") == {1: 85}


def test_thinking_is_switched_off_and_retried_without_if_refused(monkeypatch):
    import json
    import urllib.error
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    sent = []

    class Reply:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"candidates": []}'

    def fake_urlopen(request, timeout=0):
        sent.append(json.loads(request.data)["generationConfig"].get("thinkingConfig"))
        if len(sent) == 1:
            raise urllib.error.HTTPError("u", 400, "bad", {}, None)
        return Reply()
    monkeypatch.setattr(llm.urllib.request, "urlopen", fake_urlopen)
    llm._gemini_call("m", "s", "u", 9000)
    assert sent == [{"thinkingBudget": 0}, None]


def test_sqlite_statements_are_rewritten_for_postgres():
    import pgcompat
    t = pgcompat.translate
    assert t("SELECT * FROM students WHERE id = ?") == "SELECT * FROM students WHERE id = %s"
    up = t("INSERT OR REPLACE INTO documents (student_id, kind, doc_key, data_json, updated_at) VALUES (?, ?, ?, ?, ?)")
    assert up.startswith("INSERT INTO documents") and "ON CONFLICT (student_id, kind, doc_key) DO UPDATE SET data_json = EXCLUDED.data_json" in up
    assert t("INSERT OR IGNORE INTO blocked_questions (qhash) VALUES (?)").endswith("ON CONFLICT DO NOTHING")
    assert t("INSERT INTO attempts (a) VALUES (?)").endswith("RETURNING id")
    assert "SERIAL PRIMARY KEY" in t("id INTEGER PRIMARY KEY AUTOINCREMENT") and "BYTEA" in t("data BLOB")
    assert "information_schema.columns" in t("PRAGMA table_info(students)")
    assert pgcompat.Row({"a": 1, "b": 2})[1] == 2


def test_online_database_is_used_only_when_a_url_is_set(monkeypatch):
    import db
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert db.storage_kind() == "file"
    monkeypatch.setenv("DATABASE_URL", "postgresql://x")
    assert db.storage_kind() == "online"
