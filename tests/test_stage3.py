"""Stage 3: project plan, build sections, output log, section tests."""
import json

import pytest

import buildguide
import db
import llm
import progress
from test_app_flow import answer, click, log_in, new_app, sign_in_and_choose, topic_buttons  # noqa: F401

IDEA = {"title": "Soil Moisture Irrigation", "problem": "p", "novelty": "n",
        "key_components": ["ESP32", "sensor"], "difficulty": "Easy", "estimated_cost_inr": "2000", "outcome": "o"}


def good_plan():
    return {
        "title_options": ["Clear title", "Technical title", "Catchy title"],
        "summary": "You will build a thing.", "how_it_works": "It works.",
        "materials": [{"item": "ESP32", "quantity": "1", "approx_cost_inr": "500",
                       "where_to_buy": "online", "purpose": "brain"}],
        "software_tools": ["Arduino IDE - to upload code"],
        "blocks": [{"id": "a", "label": "Sensor"}, {"id": "b", "label": "ESP32 \"board\""}],
        "links": [{"from": "a", "to": "b", "label": "analog"}, {"from": "a", "to": "zzz", "label": "bad"}],
        "expected_output": {"description": "Pump turns on when dry.", "how_to_verify": ["dip sensor in water"]},
        "sections": [{"title": "Set up", "goal": "g1"}, {"title": "Sensor", "goal": "g2"}, {"title": "Pump", "goal": "g3"}],
        "safety_notes": ["Do not touch mains"], "upgrade_ideas": ["Add an app"]}


def good_section():
    return {"why": "w", "you_need": ["a"], "learn_first": [{"concept": "ADC", "explain": "e"}],
            "steps": [{"do": f"Do {i}", "why": "r"} for i in range(1, 6)],
            "code_language": "c", "code": "int x;", "check_output": ["Value changes"],
            "if_stuck": [{"problem": "p", "fix": "f"}], "before_power_on": ["check wiring"]}


def test_validate_plan_cleans_and_drops_bad_links():
    plan = buildguide.validate_plan(good_plan())
    assert [s["id"] for s in plan["sections"]] == [1, 2, 3]
    assert len(plan["links"]) == 1                      # the link to a missing block is dropped


@pytest.mark.parametrize("change", [
    lambda p: p.update(title_options=["only one"]),
    lambda p: p.update(materials=[]),
    lambda p: p.update(blocks=[{"id": "a", "label": "x"}]),
    lambda p: p.update(sections=[{"title": "one"}]),
    lambda p: p.update(expected_output={}),
])
def test_validate_plan_rejects_incomplete(change):
    p = good_plan()
    change(p)
    with pytest.raises(ValueError):
        buildguide.validate_plan(p)


def test_diagram_text_is_safe_and_complete():
    dot = buildguide.diagram_dot(buildguide.validate_plan(good_plan()))
    assert dot.startswith("digraph") and dot.rstrip().endswith("}")
    assert 'ESP32 \\"board\\"' in dot and "->" in dot


def test_validate_section():
    assert len(buildguide.validate_section(good_section())["steps"]) == 5
    bad = good_section()
    bad["steps"] = bad["steps"][:2]
    with pytest.raises(ValueError):
        buildguide.validate_section(bad)
    bad = good_section()
    bad["check_output"] = []
    with pytest.raises(ValueError):
        buildguide.validate_section(bad)


def test_plan_and_sections_are_saved_once(monkeypatch):
    student = db.get_or_create_student("Asha", "R1")
    student.update(branch="ECE", domain="IoT")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    calls = []

    def fake_ask_text(system, user, max_tokens=3000, json_mode=True):
        calls.append(system[:30])
        return json.dumps(good_plan() if "plan for ONE project" in system else good_section())

    monkeypatch.setattr(llm, "ask_text", fake_ask_text)
    plan, mode, chosen = buildguide.get_plan(student, IDEA)
    assert mode == "live" and chosen is None
    plan2, mode2, _ = buildguide.get_plan(student, IDEA)
    assert mode2 == "saved" and plan2 == plan and len(calls) == 1
    sec = plan["sections"][0]
    g1, m1 = buildguide.get_section(student, IDEA, plan, sec, None, "live")
    g2, m2 = buildguide.get_section(student, IDEA, plan, sec, None, "live")
    assert (m1, m2) == ("live", "saved") and g1 == g2 and len(calls) == 2
    db.set_chosen_title(student["id"], buildguide.plan_key(IDEA), "Clear title")
    assert db.load_plan(student["id"], buildguide.plan_key(IDEA))[1] == "Clear title"
    # a different project gets its own plan
    assert db.load_plan(student["id"], "Another project") == (None, None)


def test_build_log_round_trip():
    s = db.get_or_create_student("Asha", "R2")
    assert db.load_build_log(s["id"], "p", 1) == {"note": "", "confirmed": False}
    db.save_build_log(s["id"], "p", 1, "reading 512", True)
    assert db.load_build_log(s["id"], "p", 1) == {"note": "reading 512", "confirmed": True}


def test_section_unlock_rule_matches_topics():
    s = db.get_or_create_student("Asha", "R3")
    secs = {"topics": [{"id": 1, "title": "a"}, {"id": 2, "title": "b"}]}
    st = progress.topic_status(s["id"], "build:x", secs)
    assert [t["unlocked"] for t in st] == [True, False]
    db.save_attempt(s["id"], "build:x", 1, [], [], 60, True)
    assert [t["unlocked"] for t in progress.topic_status(s["id"], "build:x", secs)] == [True, True]


def test_research_without_google_key_returns_nothing():
    assert llm.research("anything") == ("", [])


def test_research_reads_sources(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    data = {"candidates": [{"content": {"parts": [{"text": "notes"}]},
                            "groundingMetadata": {"groundingChunks": [
                                {"web": {"uri": "https://a.example", "title": "A"}},
                                {"web": {"uri": "https://a.example", "title": "A again"}},
                                {"web": {"uri": "https://b.example"}}]}}]}
    monkeypatch.setattr(llm, "_gemini_data", lambda *a, **k: data)
    notes, sources = llm.research("q")
    assert notes == "notes"
    assert [s["url"] for s in sources] == ["https://a.example", "https://b.example"]


def test_research_failure_is_not_fatal(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")

    def boom(*a, **k):
        raise RuntimeError("quota")
    monkeypatch.setattr(llm, "_gemini_data", boom)
    assert llm.research("q") == ("", [])


def test_ideas_use_web_notes(monkeypatch):
    import agent
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    seen = {}
    monkeypatch.setattr(llm, "research", lambda q, **k: ("NOTES-HERE", [{"title": "T", "url": "https://t.example"}]))

    def fake(system, user, max_tokens=3000, json_mode=True):
        seen["user"], seen["max"] = user, max_tokens
        return json.dumps({"ideas": [{"title": "x"}]})
    monkeypatch.setattr(llm, "ask_text", fake)
    out = {}
    ideas, mode = agent.generate_ideas("ECE", "IoT", num_ideas=15, use_web=True, info=out)
    assert mode == "live" and len(ideas) == 1 and ideas[0]["title"] == "x"
    assert "NOTES-HERE" in seen["user"] and seen["max"] >= 4000
    assert out["sources"][0]["url"] == "https://t.example" and out["web_used"] == "google"


# ---------------- the whole student flow, in demo mode -----------------
def pass_all_topics(at):
    for tid in (1, 2, 3, 4):
        at = click(at, key=f"open_{tid}")
        at = click(at, "Take the test")
        at = answer(at, correct=True)
        at = click(at, "Back to the topic list")
    return at


def test_plan_can_be_previewed_but_sections_stay_locked_until_foundations_pass():
    at = new_app()
    at = sign_in_and_choose(at)
    assert not [b for b in at.button if "Open my project plan" in b.label]
    at = click(at, "Preview my project plan and materials")
    assert at.session_state["view"] == "plan" and not at.exception
    assert at.dataframe                                              # the materials list is visible
    assert not [b for b in at.button if b.key and b.key.startswith("sec_")]   # no section can be opened
    assert any("preview" in i.value for i in at.info)
    at.session_state["section_id"] = 1
    at.session_state["view"] = "section"
    at = at.run()
    assert at.session_state["view"] == "topics"


def test_full_build_flow():
    at = new_app()
    at = sign_in_and_choose(at)
    at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    assert at.session_state["view"] == "plan" and not at.exception
    assert not any("preview" in i.value for i in at.info)
    assert any("Demo mode" in w.value for w in at.warning)
    assert len(at.radio) == 1 and len(at.radio[0].options) == 3       # three title options
    assert at.dataframe                                                # materials table
    assert at.get("graphviz_chart")                                           # block diagram

    # only section 1 is open
    secs = [b.label for b in at.button if b.key and b.key.startswith("sec_")]
    assert secs == ["Open"]

    at = click(at, key="sec_1")
    assert at.session_state["view"] == "section" and not at.exception
    assert not [b for b in at.button if b.label == "Take the section test"]   # needs the output saved first

    # saving without ticking and noting is refused
    at = click(at, "Save my output")
    assert at.error and not [b for b in at.button if b.label == "Take the section test"]

    # tick every check, write a note, save
    for c in at.checkbox:
        c.check()
    at.text_area[0].input("The reading changed from 300 to 700 in water")
    at = click(at, "Save my output")
    assert any("Saved" in s.value for s in at.success)

    # the I'm stuck helper answers (demo message)
    at.text_area[1].input("My sensor shows 0 all the time")
    at = click(at, "Ask the mentor")
    assert any("Demo mode" in i.value for i in at.info)

    at = click(at, "Take the section test")
    assert at.session_state["view"] == "stest"
    at = answer(at, correct=False)
    assert at.session_state["view"] == "sresult" and not at.session_state["section_result"]["passed"]
    at = click(at, "Retake with new questions")
    at = answer(at, correct=True)
    assert at.session_state["section_result"]["passed"]
    at = click(at, "Back to the plan")
    secs = [b.label for b in at.button if b.key and b.key.startswith("sec_")]
    assert secs == ["Review", "Open"]                                   # section 2 is now open


def test_locked_section_cannot_be_opened_by_force():
    at = new_app()
    at = sign_in_and_choose(at)
    at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    at.session_state["section_id"] = 3
    at.session_state["view"] = "section"
    at = at.run()
    assert at.session_state["view"] == "plan"


def test_section_test_cannot_be_reached_without_saved_output_but_progress_persists():
    at = new_app()
    at = sign_in_and_choose(at)
    at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    at = click(at, key="sec_1")
    for c in at.checkbox:
        c.check()
    at.text_area[0].input("Saw the value change")
    at = click(at, "Save my output")
    at = click(at, "Log out")
    at = log_in(at)
    at = click(at, "Continue where I left off")
    # demo content is never saved, so the foundations page loads first and shows everything is passed
    assert at.session_state["view"] == "topics"
    at = click(at, "Open my project plan and build guide")
    at = click(at, key="sec_1")
    assert [b for b in at.button if b.label == "Take the section test"]   # the saved output is remembered
