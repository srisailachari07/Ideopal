"""Diagram questions, the detailed build guide, extra plan diagrams."""
import json

import buildguide
import db
import diagrams
import foundation
import llm
from test_app_flow import answer, click, new_app, sign_in_and_choose
from test_stage3 import IDEA, good_plan, good_section, pass_all_topics

DIAGRAM = {"title": "Signal path", "kind": "flow",
           "nodes": [{"id": "a", "label": "Sensor"}, {"id": "b", "label": "Amplifier"}, {"id": "c", "label": "ADC"}],
           "edges": [{"from": "a", "to": "b", "label": ""}, {"from": "b", "to": "c", "label": ""}]}


def q(with_diagram=False, i=0):
    return {"question": f"Q{i}?", "options": ["a", "b", "c", "d"], "correct_index": 1, "explanation": "e",
            "topic_tag": "t", "diagram": DIAGRAM if with_diagram else None}


def test_questions_keep_a_clean_diagram_and_null_means_no_picture():
    qs = [q(True, 0), q(False, 1)]
    qs[1].pop("diagram")                                                  # a missing field is fine too
    qs.append(dict(q(True, 2), diagram={"nodes": [{"id": "a", "label": "x"}], "edges": []}))   # unusable picture
    out = foundation.make_validate_test(3)({"questions": qs})
    assert out[0]["diagram"]["nodes"][0]["label"] == "Sensor"
    assert out[1]["diagram"] is None and out[2]["diagram"] is None


def test_test_writers_are_told_to_include_diagram_questions():
    assert "add a \"diagram\"" in foundation.LESSON_TEST_SYSTEM
    assert "add a \"diagram\"" in buildguide.SECTION_TEST_SYSTEM
    assert '"diagram": null' in foundation.TEST_SHAPE


def test_the_demo_test_has_picture_questions():
    qs = foundation.demo_test(10)
    assert sum(1 for x in qs if x["diagram"]) == 2


def test_grading_passes_the_diagram_to_the_review():
    import grading
    r = grading.grade([q(True)], [0])
    assert r["wrong"][0]["diagram"]["title"] == "Signal path"


def test_topic_test_shows_the_picture_and_the_review_shows_it_again():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    at = click(at, "Take the test")
    at = click(at, "Start the exam")
    assert len(at.get("graphviz_chart")) == 2                             # two picture questions in the demo test
    assert any("Look at this diagram" in m.value for m in at.markdown)
    for i, q in enumerate(at.session_state["test"]["questions"]):
        at.radio[i].set_value(q["options"][(q["correct_index"] + 1) % 4])
    at = click(at, key=[b.key for b in at.button if b.key and b.key.startswith("submit_")][0])
    assert at.session_state["view"] == "sresult" or at.session_state["view"] == "result"
    assert len(at.get("graphviz_chart")) == 2                             # the missed picture questions are shown again


def test_lesson_shows_a_diagram_with_each_concept_and_overview_diagrams():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    assert len(at.get("graphviz_chart")) >= 2                             # one in Learn, one in Diagrams


def test_section_guide_validator_keeps_the_detail():
    g = good_section()
    g["steps"] = [{"do": "Plug in", "details": "Use the USB cable.", "expect": "A red LED lights.", "why": "power"}] * 5
    g.update(time_needed="2 hours", prepare=["USB cable"], connections=[{"from": "VCC", "to": "3.3V", "note": "power"}],
             code_explained=[{"part": "int x;", "meaning": "makes a number"}], test_procedure=["Open the monitor"],
             recap=["You read a sensor"])
    out = buildguide.validate_section(g)
    assert out["version"] == buildguide.SECTION_VERSION
    assert out["steps"][0]["expect"] == "A red LED lights." and out["connections"][0]["to"] == "3.3V"
    assert out["code_explained"][0]["part"] == "int x;" and out["recap"] == ["You read a sensor"]
    assert out["time_needed"] == "2 hours" and out["prepare"] == ["USB cable"]


def test_an_old_short_guide_is_written_again_but_progress_is_kept(monkeypatch):
    student = db.get_or_create_student("Asha", "R1")
    student.update(branch="ECE", domain="IoT")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    plan = buildguide.validate_plan(good_plan())
    db.save_section(student["id"], buildguide.plan_key(IDEA), 1, {"why": "old", "steps": [{"do": "x", "why": ""}]})
    db.save_build_log(student["id"], buildguide.plan_key(IDEA), 1, "my note", True)
    monkeypatch.setattr(llm, "ask_text", lambda *a, **k: json.dumps(good_section()))
    g, mode = buildguide.get_section(student, IDEA, plan, plan["sections"][0], None, "live")
    assert mode == "live" and g["version"] == buildguide.SECTION_VERSION
    assert db.load_build_log(student["id"], buildguide.plan_key(IDEA), 1) == {"note": "my note", "confirmed": True}


def test_new_plans_carry_tools_time_and_extra_diagrams():
    p = good_plan()
    p.update(tools_needed=["multimeter"], total_time="8 weeks", extra_diagrams=[DIAGRAM, {"bad": 1}])
    out = buildguide.validate_plan(p)
    assert out["tools_needed"] == ["multimeter"] and out["total_time"] == "8 weeks" and len(out["extra_diagrams"]) == 1
    assert buildguide.validate_plan(good_plan())["extra_diagrams"] == []   # optional


def test_extra_diagrams_are_added_to_an_old_plan_without_touching_it(monkeypatch):
    student = db.get_or_create_student("Asha", "R2")
    student.update(branch="ECE", domain="IoT")
    plan = buildguide.validate_plan(good_plan())
    db.save_plan(student["id"], buildguide.plan_key(IDEA), plan)
    db.set_chosen_title(student["id"], buildguide.plan_key(IDEA), "Clear title")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setattr(llm, "ask_text", lambda *a, **k: json.dumps({"extra_diagrams": [DIAGRAM]}))
    new = buildguide.add_extra_diagrams(student, IDEA, plan)
    saved, chosen = db.load_plan(student["id"], buildguide.plan_key(IDEA))
    assert new["sections"] == plan["sections"] and saved["extra_diagrams"][0]["title"] == "Signal path"
    assert chosen == "Clear title"                                          # the title choice survives


def test_roadmap_is_made_from_the_sections():
    r = buildguide.roadmap(buildguide.validate_plan(good_plan()))
    assert [n["label"] for n in r["nodes"]] == ["1. Set up", "2. Sensor", "3. Pump"] and len(r["edges"]) == 2
    assert diagrams.clean_diagram(r) is not None


def test_plan_and_section_screens_show_the_new_detail():
    at = new_app()
    at = sign_in_and_choose(at)
    at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    assert not at.exception
    assert len(at.get("graphviz_chart")) >= 3                              # block diagram, extra diagram, roadmap
    assert any("Estimated time" in m.label for m in at.get("metric"))
    at = click(at, key="sec_1")
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Get ready first" in text
    assert any("You should see:" in s.value for s in at.success)           # each step says what to expect
    assert at.dataframe                                                    # the connections table
    assert any("Test it" in s.value for s in at.subheader)


def test_no_emoji_anywhere_in_the_app_text():
    import re, glob
    pat = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐✅❌️]")
    for f in glob.glob(str(__import__("pathlib").Path(__file__).parent.parent / "*.py")):
        assert not pat.search(open(f, encoding="utf-8").read()), f


def test_home_progress_rail_has_plain_status_words():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, "Home")
    rail = " ".join(m.value for m in at.markdown if "pm-rail" in m.value)
    for word in ("Project idea", "Foundations", "Plan and build", "IEEE paper", "Project book", "In progress", "Locked"):
        assert word in rail
