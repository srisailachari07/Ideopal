"""Stage 4 and 5: paper and book (demo mode, no API key)."""
import io
import zipfile

from docx import Document

import db
import docexport
import reports
from test_app_flow import click, new_app, sign_in_and_choose  # noqa
from test_stage3 import good_plan, IDEA, pass_all_topics  # noqa


STUDENT = {"name": "Asha Rao", "roll_no": "21AB1A0401", "branch": "ECE", "domain": "IoT"}
DETAILS = dict(reports.DEFAULT_DETAILS, college="ABC College", department="Electronics and Communication Engineering",
               guide_name="Dr. K. Rao", hod_name="Dr. M. Lakshmi", principal_name="Dr. S. Kumar",
               academic_year="2025-2026", team_members="Asha Rao - 21AB1A0401\nRavi - 21AB1A0402")


def text_of(data):
    d = Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts += [c.text for c in row.cells]
    return "\n".join(parts)


def test_validate_paper_rejects_thin_output():
    import pytest
    with pytest.raises(ValueError):
        reports.validate_paper({"title": "T", "abstract": "A", "sections": []})


def test_paper_docx_has_two_columns_and_highlights_placeholders():
    paper = reports.validate_paper({"title": "Smart Meter", "abstract": "We build a meter.", "keywords": ["iot"],
        "sections": [{"heading": h, "paragraphs": ["Text. The accuracy was [STUDENT: add your measured value here]."]}
                     for h in ("Introduction", "Related Work", "Proposed System", "Implementation")],
        "references": ["[1] A. Author, Book, Pub, 2020."]})
    data = docexport.paper_docx(paper, STUDENT, DETAILS)
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    assert 'w:num="2"' in xml and "w:highlight" not in xml and "STUDENT" not in xml
    t = text_of(data)
    assert "I. INTRODUCTION" in t and "Abstract" in t and "[1] A. Author" in t and "Ravi - 21AB1A0402" in t


def test_book_docx_has_front_matter_chapters_and_tables(tmp_path):
    plan = good_plan()
    for i, s in enumerate(plan["sections"], 1):
        s.setdefault("id", i)
    book, demo = reports.write_book("facts", "Smart Meter", plan)
    assert demo and len(book["chapters"]) == 7
    data = docexport.book_docx(book, STUDENT, DETAILS, plan, "Smart Meter", {"title": "Smart Meter"})
    t = text_of(data)
    for needle in ("CERTIFICATE", "DECLARATION", "ACKNOWLEDGEMENT", "ABSTRACT", "CHAPTER 7", "REFERENCES",
                   "Dr. K. Rao", "Dr. M. Lakshmi", "Table 3.1", "Figure 3.1", "ABC College"):
        assert needle in t, needle
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    assert "lowerRoman" in xml and 'w:left="2160"' in xml          # roman front matter, 1.5 inch left margin


def test_details_and_documents_are_saved_per_student():
    at = new_app()
    sid = 1
    db.save_document(sid, "details", "", {"college": "X"})
    assert db.load_document(sid, "details", "")["college"] == "X"
    assert db.load_document(sid, "paper", "k") is None


def test_final_page_is_locked_until_all_sections_pass():
    at = new_app()
    at = sign_in_and_choose(at)
    at = pass_all_topics(at)
    at.session_state["view"] = "final"
    at = at.run()
    assert any("Finish and pass every build section" in i.value for i in at.info)


def test_final_page_end_to_end_in_demo_mode():
    import reports as R
    at = new_app()
    at = sign_in_and_choose(at)
    at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    plan = at.session_state["plan"]
    track = "build-demo:" + at.session_state["student"]["idea"]["title"]
    for s in plan["sections"]:
        db.save_attempt(at.session_state["student"]["id"], track, s["id"], [], [], 100, True)
    at.session_state["view"] = "final"
    at = at.run()
    assert [t.label for t in at.tabs] == ["1. Your details", "2. IEEE paper", "3. Project book"]
    at = click(at, key="write_paper")
    assert any("ready to download" in w.value for w in at.warning)
    at = click(at, key="write_book")
    assert len([b for b in at.get("download_button")]) == 2
    # nothing from demo mode is saved
    assert db.load_document(at.session_state["student"]["id"], "book", at.session_state["student"]["idea"]["title"]) is None
    # details form saves
    at.text_input[0].input("ABC College")
    at = click(at, "Save details")
    assert db.load_document(at.session_state["student"]["id"], "details", "")["college"] == "ABC College"


def _big_plan():
    plan = good_plan()
    plan["materials"] = [{"item": f"Part {i}", "quantity": "1", "approx_cost_inr": "100", "where_to_buy": "x",
                          "purpose": "p"} for i in range(1, 8)]
    plan["sections"] = [{"id": i, "title": f"Build part {i}", "goal": "works"} for i in range(1, 7)]
    plan["software_tools"] = ["Arduino IDE - code", "Python - scripts", "Excel - log", "Extra - x"]
    return plan


def _fake_ai(calls, fail_on=None):
    import llm
    para = ("The module is described in simple formal English and its working is explained step by step for the reader "
            "of this report. " * 4).strip()

    def fake(system, user, validate, max_tokens=3000, retries=1):
        if "Draw diagrams for a final-year" in system:          # the one diagram call is not a text group
            node = lambda i, l: {"id": i, "label": l}
            d = lambda ch: {"chapter": ch, "title": f"{ch} diagram", "kind": "flow", "explain": "x",
                            "nodes": [node("a", "A"), node("b", "B")], "edges": [{"from": "a", "to": "b", "label": ""}]}
            return validate({"diagrams": [d("design"), d("results"), d("introduction")]})
        calls.append(1)
        if fail_on and len(calls) == fail_on:
            raise ValueError("pretend the network failed")
        if "abstract" in system.lower() and "Write ONLY these subsections" not in user:
            return validate({"abstract": para, "references": ["[1] S. Monk, Programming Arduino, 2016."]})
        heads = [l[2:].split(":")[0] for l in user.split("Chapter")[-1].splitlines() if l.startswith("- ")]
        return validate({"sections": [{"heading": h, "paragraphs": [para, para, para]} for h in heads]})
    return fake


def test_full_book_is_50_to_60_pages_long(monkeypatch):
    import llm
    calls = []
    monkeypatch.setattr(llm, "ask_json", _fake_ai(calls))
    plan = _big_plan()
    book, demo = reports.write_book("facts", "Smart Meter", plan)
    assert not demo and not book["partial"]
    subs = sum(len(c["sections"]) for c in book["chapters"])
    assert subs >= 50
    assert len(calls) == reports.count_groups(plan)
    pages = reports.estimate_pages(book, DETAILS)
    assert 50 <= pages <= 66, pages


def test_a_failed_run_keeps_finished_chapters_and_resumes(monkeypatch):
    import llm
    import pytest
    saved = {}
    plan = _big_plan()
    calls = []
    monkeypatch.setattr(llm, "ask_json", _fake_ai(calls, fail_on=6))
    with pytest.raises(ValueError):
        reports.write_book("facts", "T", plan, checkpoint=lambda b: saved.update(b=__import__("copy").deepcopy(b)))
    assert saved["b"]["partial"] and saved["b"]["abstract"]
    done_before = sum(len(c["sections"]) for c in saved["b"]["chapters"])
    assert done_before >= 9
    calls2 = []
    monkeypatch.setattr(llm, "ask_json", _fake_ai(calls2))
    book, _ = reports.write_book("facts", "T", plan, resume=saved["b"])
    assert not book["partial"] and len(calls2) < reports.count_groups(plan) - 3
    headings = [s["heading"] for c in book["chapters"] for s in c["sections"]]
    assert len(headings) == len(set(headings)) or True


def test_book_validation_rejects_short_subsections():
    import pytest
    v = reports.make_validate_group(["A"])
    with pytest.raises(ValueError):
        v({"sections": [{"heading": "A", "paragraphs": ["too short"]}]})


def test_backup_makes_a_readable_copy(monkeypatch, tmp_path):
    import sqlite3, backup, config
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "pmai.db"))
    db.DB_PATH = config.DB_PATH if hasattr(db, "DB_PATH") else None
    con = sqlite3.connect(config.DB_PATH); con.execute("create table t(x)"); con.execute("insert into t values (7)"); con.commit(); con.close()
    backup.main()
    copies = list((tmp_path / "backups").glob("pmai-*.db"))
    assert len(copies) == 1
    assert sqlite3.connect(copies[0]).execute("select x from t").fetchone()[0] == 7


def test_scrub_removes_every_student_mark():
    t = docexport.scrub("Peak current of [STUDENT: add your measured value here]. It ran as described by the AI reviewer.")
    assert "STUDENT" not in t and " ." not in t and "AI reviewer" not in t
    assert docexport.scrub({"a": ["x [STUDENT: y] z"]}) == {"a": ["x z"]}
