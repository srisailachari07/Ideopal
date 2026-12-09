"""Learning environment, hardware guide, check script and feedback form."""
import ast
import json
from pathlib import Path

import db
import hardware_guide as hw
import labguide
import toolguide

BRANCHES = json.loads((Path(__file__).parent.parent / "branches.json").read_text())


def test_hardware_entries_are_complete():
    for k, h in hw.HW.items():
        assert h["name"] and h["what"] and len(h["steps"]) >= 3 and h["test"] and h["expect"] and h["fails"], k


def test_domain_rules_point_at_real_hardware():
    for _, ids in hw.HW_DOMAIN_RULES:
        for i in ids:
            assert i in hw.HW, i


def test_every_branch_and_domain_gets_a_lab_path_and_script():
    for branch, domains in BRANCHES.items():
        for d in domains:
            path = labguide.learning_path(branch, d)
            assert len(path) >= len(labguide.COMPUTER_STEPS) + 2
            ast.parse(labguide.check_script(branch, d))
            assert "Step 1." in labguide.as_text(branch, d)


def test_iot_gets_boards_and_software_domains_do_not():
    ids = labguide.hardware_ids("ECE", "Internet of Things (IoT)")
    assert ids[:3] == ["breadboard", "multimeter", "power"] and "esp32" in ids and "dht" in ids
    assert labguide.hardware_ids("CSE / IT", "Web Development") == []
    assert "fpga" in labguide.hardware_ids("ECE", "FPGA-based Design")


def test_plan_parts_come_first():
    plan = {"materials": [{"item": "NEO-6M GPS module", "purpose": "location"}, {"item": "SIM800L", "purpose": "SMS"}], "tech_stack": []}
    ids = labguide.hardware_ids("ECE", "Embedded Systems", plan)
    assert "gps" in ids[:5] and "gsm" in ids[:5]


def test_hardware_match_by_words():
    assert "ultrasonic" in hw.match("Connect the HC-SR04 ultrasonic sensor")
    assert hw.match("write the chapter on literature review") == []


def test_feedback_roundtrip(tmp_path):
    sid = db.get_or_create_student("Fb Student", "FB001")["id"]
    db.add_feedback(sid, "Student", 5, {"Speed": 3, "Bogus": 5}, "clear", "slow", "add videos", "home")
    db.add_feedback(None, "Teacher or guide", 9, {}, "", "", "more labs")
    rows = db.list_feedback()
    assert len(rows) >= 2
    mine = [r for r in rows if r["roll_no"] == "FB001"][0]
    assert mine["ratings"] == {"Speed": 3} and mine["rating"] == 5
    assert max(r["rating"] for r in rows) == 5            # 9 was clamped
    s = db.feedback_summary()
    assert s["count"] >= 2 and 1 <= s["average"] <= 5


def test_login_session_extends(tmp_path):
    sid = db.get_or_create_student("Login Student", "LG001")["id"]
    t = db.create_login_session(sid)
    db.extend_login_session(t)
    assert db.student_for_login_session(t)["id"] == sid
    assert db.SESSION_DAYS >= 30


def _idea(title):
    return {"title": title, "category": "major"}


def test_project_list_limit_switch_delete():
    sid = db.get_or_create_student("Multi Student", "MP001")["id"]
    db.save_choice(sid, "ECE", "Embedded Systems", _idea("Old project"))      # chosen before the list existed
    assert [p["plan_key"] for p in db.list_projects(sid)] == ["Old project"]   # adopted, not lost
    assert db.choose_project(sid, "ECE", "Embedded Systems", _idea("Second"))
    assert db.choose_project(sid, "ECE", "Embedded Systems", _idea("Third"))
    assert db.max_projects() == 3
    assert not db.choose_project(sid, "ECE", "Embedded Systems", _idea("Fourth"))   # limit of 3
    assert db.get_student(sid)["idea"]["title"] == "Third"                          # unchanged by the refused one
    assert db.choose_project(sid, "ECE", "Embedded Systems", _idea("Second"))       # re-choosing an existing one is fine
    db.save_plan(sid, "Old project", {"x": 1})
    db.save_document(sid, "book", "Old project", {"a": 1})
    db.save_document(sid, "book", "Second", {"a": 2})
    old = [p for p in db.list_projects(sid) if p["plan_key"] == "Old project"][0]
    assert db.project_progress(sid, "Old project")["book"] and db.project_progress(sid, "Old project")["plan"]
    assert db.switch_project(sid, old["id"]) and db.get_student(sid)["idea"]["title"] == "Old project"
    assert db.delete_project(sid, old["id"])
    assert db.get_student(sid)["idea"] is None
    assert db.load_document(sid, "book", "Old project") in (None, {}) or not db.load_document(sid, "book", "Old project")
    assert db.load_document(sid, "book", "Second")                       # other project untouched
    assert len(db.list_projects(sid)) == 2 and db.can_add_project(sid)


def test_temporary_storage_detection(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("PMAI_FORCE_TEMPORARY", raising=False)
    assert db.is_temporary() is False                      # a normal computer
    monkeypatch.setenv("PMAI_FORCE_TEMPORARY", "1")
    assert db.is_temporary() is True
    monkeypatch.setenv("DATABASE_URL", "postgresql://x")
    assert db.is_temporary() is False                      # the permanent database is set


def test_topic_search_reaches_the_prompt():
    import agent
    msg = agent.build_user_message("ECE", "VLSI Design and Verification", "", "", 3, topic="clock gating")
    assert "clock gating" in msg and "searched for projects about" in msg
    assert "searched for" not in agent.build_user_message("ECE", "VLSI Design and Verification", "", "", 3)


def test_init_db_runs_once_online(monkeypatch):
    calls = []
    monkeypatch.setattr(db, "_make_tables", lambda: calls.append(1))
    monkeypatch.setattr(db, "database_url", lambda: "postgresql://example/x")
    db._READY.discard("postgresql://example/x")
    db.init_db(); db.init_db(); db.init_db()
    assert len(calls) == 1
    db._READY.discard("postgresql://example/x")


def test_idea_library_keeps_everything():
    sid = db.get_or_create_student("Lib Student", "LB001")["id"]
    a = {"title": "A", "category": "major"}
    b = {"title": "B", "category": "major"}
    m = {"title": "M", "category": "minor", "study_year": "2nd year"}
    db.save_ideas(sid, "VLSI", [a, b, m])
    db.save_ideas(sid, "VLSI", [{"title": "C", "category": "major"}, dict(a, extra=1)])    # a "new set" adds, never replaces
    titles = [i["title"] for i in db.saved_ideas(sid, "VLSI", "major")]
    assert titles == ["A", "B", "C"]
    assert [i["title"] for i in db.saved_ideas(sid, "VLSI", "minor", "2nd year")] == ["M"]
    assert db.saved_ideas(sid, "Embedded", "major") == []
    assert db.saved_ideas(sid, "VLSI", "major")[0].get("extra") == 1
    db.save_choice(sid, "ECE", "Old domain", {"title": "Chosen before", "category": "major"})
    db.adopt_chosen_ideas(sid)
    assert [i["title"] for i in db.saved_ideas(sid, "Old domain")] == ["Chosen before"]


def test_base_papers_flow_with_fake_index():
    import basepapers
    def fake(q, kind, **k):
        return [{"DOI": "10.1109/A.%d" % n, "title": ["Voltage droop prediction %s clock gating" % w],
                 "author": [{"given": "A B", "family": "Rao", "affiliation": [{"name": "IIT Madras"}]}],
                 "issued": {"date-parts": [[2022]]}, "container-title": ["IEEE TVLSI"], "volume": "3", "type": kind}
                for n, w in enumerate(["transformer", "recurrent", "adaptive"])]
    idea = {"title": "Voltage droop prediction with clock gating", "problem": "droop"}
    papers, err = basepapers.find(idea, "VLSI", fetch=fake, count=4, this_year=2026)
    assert err == "" and 3 <= len(papers) <= 4
    assert papers[0]["citation"].startswith("A. B. Rao,") and "doi: 10.1109/A." in papers[0]["citation"]
    assert papers[0]["affiliations"] == ["IIT Madras"]
    s2 = lambda dois: [{"paperId": "pid%d" % i, "abstract": "We propose a droop predictor. It cuts errors by 32% at 1 GHz.",
                        "authors": []} for i, _ in enumerate(dois)]
    basepapers.enrich(papers, fetch=s2)
    assert papers[0]["s2_url"].endswith("pid0") and "32%" in papers[0]["abstract"]
    papers, syn = basepapers.analyse(idea, papers, None, lambda: False)
    assert "32%" in papers[0]["results"] and syn
    # index unreachable: honest message, no invented papers
    none, err = basepapers.find(idea, "VLSI", fetch=lambda *a, **k: (_ for _ in ()).throw(OSError("blocked")))
    assert none == [] and "IEEE Xplore" in err


def test_project_pdf_has_all_parts():
    import problem, projectpdf, basepapers
    idea = {"title": "Droop Tool", "problem": "Droops cause errors", "outcome": "A predictor", "category": "major",
            "software_needed": ["Python", "Verilator"]}
    pdf = projectpdf.project_pdf({"name": "S", "roll_no": "R1"}, idea, "ECE", "VLSI", problem.simple(idea, "VLSI"), None)
    assert pdf.startswith(b"%PDF") and len(pdf) > 2000
    p = {"title": "T", "doi": "10.1109/X", "url": "https://doi.org/10.1109/X", "authors": ["A. B"], "venue": "IEEE X", "year": 2022,
         "citation": "c", "problem": "p", "method": "m", "results": "r"}
    pdf2 = projectpdf.project_pdf({"name": "S", "roll_no": "R1"}, idea, "ECE", "VLSI", problem.simple(idea, "VLSI"),
                                  {"papers": [p, p, p], "synthesis": "Together..."})
    assert len(pdf2) > len(pdf)
    import docexport
    assert docexport.with_base_refs(["[1] A."], ["B.", "A."]) == ["[1] A.", "B."] or len(docexport.with_base_refs(["[1] A."], ["B."])) == 2


def test_ai_picks_only_from_verified_pool_and_checks_remembered_papers():
    import basepapers
    def fake(q, kind, rows=15, **k):
        items = {"Voltage droop prediction transformer": ("10.1109/A.1", 2023),
                 "Cooking recipe voltage app": ("10.1109/B.2", 2023),
                 "Adaptive clock droop VLSI": ("10.1109/C.3", 2021),
                 "Voltage droop clock gating prediction": ("10.1109/D.4", 2020)}
        return [{"DOI": d, "title": [t], "issued": {"date-parts": [[y]]}, "container-title": ["IEEE X"], "type": kind}
                for t, (d, y) in items.items()]
    calls = []
    def ask(system, user, validate, max_tokens=0, **k):
        calls.append(user[:20])
        if "Candidate IEEE papers" in user:
            return validate({"chosen": [0, 99, 2, 2]})          # an invalid and a repeated number are ignored
        return validate({"queries": ["voltage droop"], "known": [{"title": "Adaptive clock droop VLSI", "author": "Rao"},
                                                                  {"title": "A paper that does not exist anywhere", "author": "Nobody"}]})
    idea = {"title": "Voltage droop prediction and adaptive clock gating", "problem": "droop"}
    papers, err = basepapers.find(idea, "VLSI", fetch=fake, count=3, ask_json=ask, has_key=lambda: True, this_year=2026)
    assert err == "" and len(calls) == 2
    got = {p["doi"] for p in papers}
    assert got <= {"10.1109/A.1", "10.1109/B.2", "10.1109/C.3", "10.1109/D.4"}        # never anything outside the index
    assert len(papers) == len(got) >= 1 and all(p.get("citation") for p in papers)


def test_search_returns_the_exact_saved_project():
    sid = db.get_or_create_student("Search Student", "SR001")["id"]
    t1 = "Machine-Learning Based Voltage Droop Prediction for Accelerator Chips"
    t2 = "Clock Gating Controller for Low Power RISC-V Cores"
    db.save_ideas(sid, "VLSI", [{"title": t1, "problem": "droop", "category": "major"},
                                {"title": t2, "problem": "power", "category": "major"},
                                {"title": "Voltage Droop Monitor on FPGA", "category": "major"}])
    # pasted title, with a list number, quotes and different case, in a different domain: only that project
    for q in (t1, "1. \u201c" + t1.upper() + "\u201d", "  " + t1 + ".  "):
        hits = db.search_ideas(sid, q, "Embedded")
        assert [i["title"] for _, i in hits] == [t1] and hits[0][0] == "VLSI"
    # a topic finds every related saved project; unrelated words find none
    assert {i["title"] for _, i in db.search_ideas(sid, "voltage droop", "VLSI")} == {t1, "Voltage Droop Monitor on FPGA"}
    assert db.search_ideas(sid, "quantum cryptography blockchain", "VLSI") == []
    assert db.search_ideas(sid, "", "VLSI") == []
    # another student never sees these
    other = db.get_or_create_student("Other", "SR002")["id"]
    assert db.search_ideas(other, t1) == []


def test_idea_from_title_keeps_the_title_in_demo_mode(monkeypatch):
    import agent, llm
    monkeypatch.setattr(llm, "has_key", lambda: False)
    idea, mode = agent.idea_from_title("ECE", "VLSI", "  My   Exact   Project Title ")
    assert idea["title"] == "My Exact Project Title" and mode == "demo"
