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
