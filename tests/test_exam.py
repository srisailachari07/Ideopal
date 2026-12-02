"""Exam protection: violations, auto-submit, invigilator codes. (The browser lock itself is checked by
browser_guard_check.py, because AppTest cannot run JavaScript.)"""
import db
import config
from test_app_flow import click, new_app, sign_in_and_choose


def start_exam(at):
    at = click(at, key="open_1")
    at = click(at, "Take the test")
    return click(at, "Start the exam")


def test_questions_hidden_until_start_and_sidebar_hidden_during_exam():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    at = click(at, "Take the test")
    assert len(at.radio) == 0
    at = click(at, "Start the exam")
    assert len(at.radio) == 10
    assert any("stSidebar" in m.value for m in at.markdown)


def test_too_many_violations_auto_submits_and_is_recorded(monkeypatch):
    import examguard
    state = {"n": 0}

    def fake(*a, **k):
        state["n"] += 1
        return {"type": "tab_hidden", "violations": config.EXAM_MAX_VIOLATIONS, "seq": state["n"], "blocked": 0}
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    at = click(at, "Take the test")
    monkeypatch.setattr(examguard, "guard", fake)
    at = click(at, "Start the exam")
    assert at.session_state["view"] == "result"
    assert at.session_state["result"]["auto_submitted"] is True
    assert any("submitted automatically" in w.value for w in at.warning)
    rows = db.integrity_report()
    assert rows[0]["violations"] == config.EXAM_MAX_VIOLATIONS and rows[0]["auto_submitted"] == 1


def test_one_violation_does_not_submit(monkeypatch):
    import examguard
    monkeypatch.setattr(examguard, "guard", lambda *a, **k: {"type": "tab_hidden", "violations": 1, "seq": 1})
    at = new_app()
    at = sign_in_and_choose(at)
    at = start_exam(at)
    assert at.session_state["view"] == "test"


def test_exam_code_rules(monkeypatch):
    code, _ = db.make_exam_code(15)
    assert db.check_exam_code(code) and not db.check_exam_code("000000") and not db.check_exam_code("")
    monkeypatch.setattr(config, "REQUIRE_EXAM_CODE", True)
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    at = click(at, "Take the test")
    assert [b for b in at.button if b.label == "Start the exam"][0].disabled
    at.text_input(key=f"code_{at.session_state['test']['token']}").input(code)
    at = at.run()
    assert not [b for b in at.button if b.label == "Start the exam"][0].disabled
    at = click(at, "Start the exam")
    assert len(at.radio) == 10
