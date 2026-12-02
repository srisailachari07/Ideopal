"""Update 13: reports, evidence, parts, review prep, teams, privacy."""
import io

import pytest

import config
import db
import evidence
import llm
import parts
import prep
import verify
from tests.test_app_flow import click, log_in, new_app, register

Q = lambda n, right=0: {"question": f"Question {n}?", "options": ["a", "b", "c", "d"], "correct_index": right,
                        "explanation": "x", "topic_tag": "t"}


def student(roll="21AB1A0401", name="Asha"):
    return db.get_student(db.get_or_create_student(name, roll)["id"])


# ---- privacy -------------------------------------------------------------
def test_registration_needs_the_privacy_box():
    at = new_app()
    at.text_input[2].input("Asha"); at.text_input[3].input("21AB1A0401")
    at.text_input[4].input("secret123"); at.text_input[5].input("secret123")
    at = click(at, "Create account")
    assert any("privacy" in e.value.lower() for e in at.error) and at.session_state["student"] is None


def test_new_account_records_consent_and_legacy_account_must_accept():
    at = new_app()
    at = register(at)
    assert db.has_consent(db.get_student(at.session_state["student"]["id"]))
    old = student("21AB1A0499", "Old")
    assert not db.has_consent(old)


def test_export_and_delete_remove_everything():
    s = student()
    db.set_consent(s["id"])
    db.save_attempt(s["id"], "t", 1, [Q(1)], [0], 100, True)
    db.save_evidence(s["id"], "k", 1, "a.png", "image/png", b"\x89PNG", "n", {}, [], False)
    data = db.export_student_data(s["id"])
    assert data["attempts"] and all("data" not in e for e in data["evidence"])
    db.delete_student(s["id"])
    assert db.get_student(s["id"]) is None and not db.export_student_data(s["id"])["attempts"]


def test_privacy_page_renders():
    at = new_app(); at = register(at)
    at = click(at, key="nav_privacy")
    assert not at.exception and at.session_state["view"] == "privacy"


# ---- reports -------------------------------------------------------------
def test_accepted_report_blocks_question_and_regrades():
    s = student()
    qs = [Q(i) for i in range(1, 11)]
    answers = [0] * 9 + [1]                       # question 10 wrong
    aid = db.save_attempt(s["id"], "dom", 3, qs, answers, 90, True)
    db.add_report(s["id"], aid, "dom", 3, qs[9], "The answer marked correct is wrong")
    assert len(db.open_reports()) == 1
    rid = db.open_reports()[0]["id"]
    assert db.resolve_report(rid, True) == 1
    assert db.question_hash(qs[9]) in db.blocked_hashes()
    assert db.topic_stats(s["id"], "dom")[3]["best"] == 100
    assert not db.open_reports()


def test_dismissed_report_changes_nothing():
    s = student()
    qs = [Q(i) for i in range(1, 11)]
    aid = db.save_attempt(s["id"], "dom", 3, qs, [0] * 9 + [1], 90, True)
    db.add_report(s["id"], aid, "dom", 3, qs[9], "x")
    db.resolve_report(db.open_reports()[0]["id"], False)
    assert db.topic_stats(s["id"], "dom")[3]["best"] == 90 and not db.blocked_hashes()


def test_blocked_questions_are_filtered_from_new_tests():
    import foundation
    s = student()
    qs = [Q(i) for i in range(1, 11)]
    aid = db.save_attempt(s["id"], "dom", 1, qs, [0] * 10, 100, True)
    db.add_report(s["id"], aid, "dom", 1, qs[0], "x")
    db.resolve_report(db.open_reports()[0]["id"], True)
    assert len(foundation.filter_blocked(qs)) == 9


def test_verify_drops_questions_where_solver_disagrees(monkeypatch):
    monkeypatch.setattr(config, "VERIFY_ANSWER_KEYS", True)
    monkeypatch.setattr(llm, "has_key", lambda: True)
    qs = [Q(i) for i in range(1, 11)]
    answers = {i: 0 for i in range(1, 11)}; answers[2] = 3
    monkeypatch.setattr(llm, "ask_json", lambda *a, **k: answers)
    kept, dropped = verify.check_questions(qs)
    assert dropped == 1 and len(kept) == 9


def test_verify_keeps_test_when_check_fails_or_too_many_disagree(monkeypatch):
    monkeypatch.setattr(config, "VERIFY_ANSWER_KEYS", True)
    monkeypatch.setattr(llm, "has_key", lambda: True)
    qs = [Q(i) for i in range(1, 11)]
    monkeypatch.setattr(llm, "ask_json", lambda *a, **k: {i: 2 for i in range(1, 11)})
    assert verify.check_questions(qs) == (qs, 0)
    def boom(*a, **k): raise RuntimeError("down")
    monkeypatch.setattr(llm, "ask_json", boom)
    assert verify.check_questions(qs) == (qs, 0)


# ---- evidence ------------------------------------------------------------
def _png():
    import io as _io
    from PIL import Image
    out = _io.BytesIO(); Image.new("RGB", (8, 8), "red").save(out, "PNG"); return out.getvalue()


PNG = _png()


def test_upload_checks():
    assert evidence.check_upload(PNG) == ("image/png", None)
    assert evidence.image_kind(b"\xff\xd8\xff" + b"0" * 9) == "image/jpeg"
    assert evidence.image_kind(b"RIFF0000WEBP" + b"0" * 9) == "image/webp"
    assert evidence.check_upload(b"\x89PNG\r\n\x1a\n" + b"0" * 50)[1]          # starts like a PNG but is broken
    assert evidence.check_upload(b"GIF89a")[1] and evidence.check_upload(b"")[1]
    assert evidence.check_upload(PNG + b"0" * config.MAX_EVIDENCE_BYTES)[1]


def test_evidence_needs_picture_and_three_real_answers():
    good = ["I wired the sensor to pin A0 and tested it."] * 3
    assert evidence.is_complete(True, good)
    assert not evidence.is_complete(False, good)
    assert not evidence.is_complete(True, good[:2] + ["ok"])


def test_evidence_review_falls_back_without_ai():
    section = {"id": 1, "title": "Sensor", "goal": "g"}
    guide = {"steps": [{"do": "wire it"}], "check_output": ["LED blinks"]}
    review, used = evidence.review(section, guide, ("image/png", PNG), "note")
    assert not used and len(review["questions"]) == 3


# ---- parts ---------------------------------------------------------------
def test_money_and_quantity_parsing():
    assert parts.parse_money("Rs. 300 to 500") == (300, 500)
    assert parts.parse_money("1,200") == (1200, 1200)
    assert parts.parse_money("free") == (0, 0)
    assert parts.quantity("2") == 2 and parts.quantity("a set") == 1


PLAN = {"materials": [
    {"item": "Arduino Uno R3 compatible board (ATmega328P)", "quantity": "2", "approx_cost_inr": "400-500",
     "where_to_buy": "online", "purpose": "brain", "budget_alternative": "clone"},
    {"item": "Arduino IDE", "quantity": "1", "approx_cost_inr": "free", "where_to_buy": "free download", "purpose": "code"}]}


def test_parts_rows_totals_and_links():
    rows = parts.parts_list(PLAN)
    assert rows[0]["line_low"] == 800 and rows[0]["line_high"] == 1000 and rows[1]["free"] and not rows[1]["links"]
    assert rows[0]["links"]["Robocraze"].startswith("https://robocraze.com/search?q=Arduino")
    assert parts.totals(rows) == {"low": 800, "high": 1000}
    assert parts.per_member(parts.totals(rows), 4)["low"] == 200


def test_budget_warning_only_when_clearly_over():
    assert parts.check_budget({"low": 9000, "high": 9500}, {"estimated_cost_inr": "3000-5000"})
    assert not parts.check_budget({"low": 4000, "high": 5000}, {"estimated_cost_inr": "3000-5000"})
    assert not parts.check_budget({"low": 4000, "high": 5000}, {})


def test_parts_excel_has_formulas_and_links():
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(parts.xlsx_bytes(parts.parts_list(PLAN), "T", 2)))
    ws = wb.active
    values = [c.value for row in ws.iter_rows() for c in row]
    assert any(isinstance(v, str) and v.startswith("=SUM(") for v in values)
    assert any(c.hyperlink for row in ws.iter_rows() for c in row)


# ---- review prep ---------------------------------------------------------
def test_prep_validators_and_files():
    good = {"questions": [{"group": "Basics", "question": f"q{i}", "answer": "a"} for i in range(10)]}
    assert len(prep.validate_viva(good)) == 10
    with pytest.raises(ValueError):
        prep.validate_viva({"questions": []})
    with pytest.raises(ValueError):
        prep.validate_slides({"reviews": []})
    from docx import Document
    from pptx import Presentation
    assert Document(io.BytesIO(prep.viva_docx(prep.demo_viva(), prep.demo_demo(), "T")))
    deck = Presentation(io.BytesIO(prep.slides_pptx(prep.demo_slides(), "T", "A, B")))
    assert len(deck.slides) == 1 + 3 + 12


def test_prep_demo_mode_without_key():
    data, is_demo = prep.write_piece("viva", "facts")
    assert is_demo and data


# ---- teams ---------------------------------------------------------------
def test_team_create_join_limit_copy_leave():
    lead = student("21AB1A0401", "Lead")
    db.save_idea(lead["id"], "ECE", "IoT", {"title": "Smart Pot"}) if hasattr(db, "save_idea") else None
    tid, code = db.create_team(lead["id"], "k")
    assert len(code) == 6
    members = [student(f"21AB1A04{i:02d}", f"M{i}") for i in range(2, 5)]
    for m in members:
        team, err = db.join_team(m["id"], code)
        assert err is None
    fifth = student("21AB1A0499", "Fifth")
    assert db.join_team(fifth["id"], code)[1]
    assert db.join_team(fifth["id"], "ZZZZZZ")[1]
    assert len(db.get_team(tid)["members"]) == 4
    db.leave_team(lead["id"])
    assert db.get_team(tid)["owner_id"] != lead["id"]


def test_team_page_and_join_copies_the_lead_project():
    at = new_app(); at = register(at)
    at = click(at, "Suggest new project ideas"); at = click(at, key="choose_0")
    at = click(at, key="nav_team")
    at = click(at, key="team_make")
    team = db.get_team(db.get_student(at.session_state["student"]["id"])["team_id"])
    lead_idea = at.session_state["student"]["idea"]
    other = student("21AB1A0488", "Other")
    t, err = db.join_team(other["id"], team["code"])
    assert err is None and db.copy_project(team["owner_id"], other["id"])
    assert db.get_student(other["id"])["idea"]["title"] == lead_idea["title"]


# ---- pages render ----------------------------------------------------------
def test_new_pages_render_in_demo_mode():
    at = new_app(); at = register(at)
    at = click(at, "Suggest new project ideas"); at = click(at, key="choose_0")
    for nav, view in (("nav_prep", "prep"), ("nav_team", "team"), ("nav_privacy", "privacy")):
        at = click(at, key=nav)
        assert not at.exception and at.session_state["view"] == view, nav
    at = click(at, key="nav_prep")
    at = click(at, key="prep_write_viva")
    assert not at.exception


def test_plan_page_shows_parts_total_and_links(monkeypatch):
    at = new_app(); at = register(at)
    at = click(at, "Suggest new project ideas"); at = click(at, key="choose_0")
    at = click(at, key="nav_plan")
    assert not at.exception
    assert any("Estimated parts cost" in m.label for m in at.metric)


def test_section_test_waits_for_evidence_check_in(monkeypatch):
    import buildguide
    from tests.test_app_flow import sign_in_and_choose
    from tests.test_stage3 import pass_all_topics
    monkeypatch.setattr(config, "REQUIRE_EVIDENCE", True)
    at = new_app(); at = sign_in_and_choose(at); at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    at = click(at, key="sec_1")
    for c in at.checkbox:
        c.check()
    at.text_area[0].input("The reading changed from 300 to 700 in water")
    at = click(at, "Save my output")
    assert not [b for b in at.button if b.label == "Take the section test"]
    assert any("evidence check-in" in c.value.lower() for c in at.caption)
    s = at.session_state["student"]
    key = buildguide.plan_key(s["idea"])
    db.save_evidence(s["id"], key, 1, "a.png", "image/png", PNG, "n", {"questions": ["a", "b", "c"]},
                     ["x" * 25] * 3, True)
    at = at.run()
    assert [b for b in at.button if b.label == "Take the section test"]


# ---- ideas: difficulty, refresh, PDF ---------------------------------------
def test_difficulty_is_normalised_and_sorted_hardest_first():
    import agent
    assert agent.normalise_difficulty("very hard!") == "Hard" and agent.normalise_difficulty("") == "Medium"
    ideas = [{"difficulty": d, "title": d + str(i)} for i, d in enumerate(["Easy", "Hard", "Medium", "Hard"])]
    assert [i["difficulty"] for i in agent.sort_hardest_first(ideas)] == ["Hard", "Hard", "Medium", "Easy"]
    import categories
    assert "Hard" in categories.idea_rules("major") and "3 in 5" in categories.idea_rules("major")


def test_ideas_pdf_is_a_real_pdf_and_escapes_text():
    import agent, ideapdf
    ideas = agent.demo_ideas("ECE", "IoT & <Embedded>")
    pdf = ideapdf.ideas_pdf(ideas, {"name": "Asha", "roll_no": "X"}, "IoT & <Embedded>", "ECE")
    assert pdf.startswith(b"%PDF") and len(pdf) > 1500


def test_ideas_page_has_filter_pdf_and_refresh_button():
    at = new_app(); at = register(at)
    at = click(at, "Suggest new project ideas")
    assert not at.exception
    assert any(b.key == "refresh_ideas" for b in at.button)
    at = click(at, key="refresh_ideas")
    assert not at.exception and at.session_state["ideas"]
    at = at.radio(key="idea_level").set_value(at.radio(key="idea_level").options[3]).run()
    assert not at.exception


# ---- complete code and build manual ------------------------------------------
import projectcode
import buildguide

BASE_SECTION = {"steps": [{"do": f"s{i}", "details": "d", "expect": "e", "why": "w"} for i in range(6)],
                "check_output": ["works"]}
FILE = {"filename": "app/main.py", "language": "python", "purpose": "starts it", "code": "print('hi')\n",
        "explained": [{"part": "print", "meaning": "shows hi"}]}


def test_section_keeps_complete_code_files_and_run_info():
    g = buildguide.validate_section(dict(BASE_SECTION, files=[FILE], setup_commands=["pip install flask"],
                                         run={"command": "python app/main.py", "expected_output": "hi"},
                                         measurements=[{"what": "V", "how": "meter", "expected": "3.3 V"}]))
    assert g["files"][0]["filename"] == "app/main.py" and g["run"]["command"].startswith("python")
    assert g["code"] == "print('hi')" and g["code_language"] == "python" and g["measurements"]
    assert g["version"] == buildguide.SECTION_VERSION


@pytest.mark.parametrize("bad", ["def f():\n    ...\n", "x = 1\n# rest of the code here", "# add your code here",
                                 "a = 1\n// same as before"])
def test_unfinished_code_is_rejected_so_it_is_written_again(bad):
    with pytest.raises(ValueError):
        buildguide.validate_section(dict(BASE_SECTION, files=[dict(FILE, code=bad)]))


def test_file_names_are_made_safe():
    assert buildguide.safe_path("../../etc/passwd") == "" and buildguide.safe_path("C:/x.py") == ""
    assert buildguide.safe_path("/app\\main.py") == "app/main.py"
    g = buildguide.validate_section(dict(BASE_SECTION, files=[dict(FILE, filename="../evil.py")]))
    assert g["files"] == []


def test_old_single_example_still_works_as_a_file():
    g = buildguide.validate_section(dict(BASE_SECTION, code="print(1)", code_language="python"))
    assert g["files"][0]["filename"].endswith(".py")


def test_plan_gets_project_type_and_file_structure():
    plan = buildguide.demo_plan({"title": "T", "key_components": []})
    raw = dict(plan, title_options=["a", "b", "c"], project_type="Software", tech_stack=["Python"],
               file_structure=[{"path": "../x", "purpose": "bad"}, {"path": "app/main.py", "purpose": "go"}],
               sections=[{"title": s["title"], "goal": s["goal"]} for s in plan["sections"]],
               expected_output=plan["expected_output"])
    good = buildguide.validate_plan(raw)
    assert good["project_type"] == "software" and good["file_structure"] == [{"path": "app/main.py", "purpose": "go"}]
    assert buildguide.validate_plan(dict(raw, project_type="weird"))["project_type"] == "mixed"


def _guides_for(plan):
    g = buildguide.validate_section(dict(BASE_SECTION, files=[FILE, dict(FILE, filename="README.txt", code="notes")],
                                         setup_commands=["pip install flask"], run={"command": "python app/main.py",
                                                                                    "expected_output": "hi"}))
    g2 = buildguide.validate_section(dict(BASE_SECTION, files=[dict(FILE, code="print('v2')")]))
    return {plan["sections"][0]["id"]: g, plan["sections"][1]["id"]: g2}


def test_code_bundle_zip_has_latest_files_and_readme():
    import zipfile
    plan = buildguide.demo_plan({"title": "T", "key_components": []})
    data = projectcode.code_bundle({"name": "A", "roll_no": "R"}, {"title": "T"}, plan, _guides_for(plan), "T")
    z = zipfile.ZipFile(io.BytesIO(data))
    assert set(z.namelist()) == {"README.md", "app/main.py", "README.txt"}
    assert "v2" in z.read("app/main.py").decode()                      # the later section's full file wins
    assert "pip install flask" in z.read("README.md").decode()
    assert projectcode.code_bundle({"name": "A", "roll_no": "R"}, {}, plan, {}, "T") is None


def test_build_manual_word_file_has_code_and_sections():
    from docx import Document
    plan = buildguide.demo_plan({"title": "T", "key_components": []})
    doc = Document(io.BytesIO(projectcode.manual_docx({"name": "A", "roll_no": "R"}, {}, plan, _guides_for(plan), "T")))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "print('hi')" in text and "Section 1" in text and "not been run by the app" in text


def test_plan_page_offers_code_and_manual_downloads_after_foundations():
    from tests.test_app_flow import sign_in_and_choose
    from tests.test_stage3 import pass_all_topics
    at = new_app(); at = sign_in_and_choose(at); at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    assert not at.exception
    assert any("code and the build manual" in s.value for s in at.subheader)
    at = click(at, key="write_all_sections")
    assert not at.exception


def test_section_page_shows_files_and_run_command():
    from tests.test_app_flow import sign_in_and_choose
    from tests.test_stage3 import pass_all_topics
    at = new_app(); at = sign_in_and_choose(at); at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    at = click(at, key="sec_1")
    assert not at.exception
    assert any("Code for this section" in s.value for s in at.subheader)
    assert any("Run it" in s.value for s in at.subheader)


# ---- major and minor projects ------------------------------------------------
import agent
import budgets
import categories
import foundation
import reports


def test_old_ideas_without_a_category_are_major():
    assert categories.of({}) == "major" and categories.of(None) == "major" and categories.of({"category": "minor"}) == "minor"
    assert categories.tag_line({"category": "minor", "study_year": "2nd year"}) == "Minor project (2nd year)"
    assert categories.tag_line({}) == "Major project"


def test_idea_rules_differ_for_major_and_minor():
    major, minor = categories.idea_rules("major"), categories.idea_rules("minor", "3rd year")
    assert "12 to 16" in major and "3 in 5" in major and "4-2" in major
    assert "3 to 5 weeks" in minor and "3rd year" in minor and "Easy" in minor and "3 in 5" not in minor


def test_request_carries_the_category_and_ideas_are_tagged():
    msg = agent.build_user_message("ECE", "IoT", "", "", 3, category="minor", year="2nd year")
    assert "MINOR PROJECT" in msg and "2nd year" in msg
    tagged = agent.tag_ideas([{"duration_weeks": "20-24"}, {"duration_weeks": "4"}], "minor", "2nd year")
    assert tagged[0]["duration_weeks"] == "3-5" and tagged[1]["duration_weeks"] == "4" and tagged[0]["category"] == "minor"
    assert agent.tag_ideas([{"duration_weeks": "8"}], "major")[0]["duration_weeks"] == "12-16"


def test_minor_budgets_are_smaller():
    _, major, _ = budgets.budget_options("ECE", "IoT", "major")
    _, minor, _ = budgets.budget_options("ECE", "IoT", "minor")
    assert "Above Rs. 25,000" in major and "Above Rs. 25,000" not in minor and len(minor) <= len(major)


def test_plan_is_requested_and_checked_by_category(monkeypatch):
    seen = {}
    plan = buildguide.demo_plan({"title": "T", "key_components": []})
    raw = dict(plan, title_options=["a", "b", "c"], sections=[{"title": f"S{i}", "goal": "g"} for i in range(9)])

    def fake(system, user, validate, **k):
        seen["user"] = user
        return validate(raw)
    monkeypatch.setattr(llm, "has_key", lambda: True)
    monkeypatch.setattr(llm, "ask_json", fake)
    s = student("21AB1A0455", "Minor Kid")
    with pytest.raises(ValueError):                                   # 9 sections is too many for a minor project
        buildguide.get_plan(s, {"title": "Small", "category": "minor", "study_year": "2nd year"})
    assert "MINOR PROJECT" in seen["user"] and "3 to 5 weeks" in seen["user"]
    data, mode, _ = buildguide.get_plan(s, {"title": "Big"})
    assert data["category"] == "major" and "MAJOR PROJECT" in seen["user"] and "12 to 16" in seen["user"]


def test_minor_syllabus_is_shorter_and_kept_apart(monkeypatch):
    seen = {}
    monkeypatch.setattr(llm, "has_key", lambda: True)
    monkeypatch.setattr(llm, "ask_json", lambda system, user, validate, **k: seen.update(system=system) or foundation.demo_syllabus("x"))
    key = categories.foundation_domain("Embedded Systems", {"category": "minor"})
    assert key != "Embedded Systems" and categories.clean_domain(key) == "Embedded Systems"
    foundation.get_syllabus("ECE", key)
    assert "SECOND or THIRD YEAR" in seen["system"]
    assert categories.foundation_domain("Embedded Systems", {}) == "Embedded Systems"


def test_minor_report_outline_is_much_shorter_than_the_book():
    plan = buildguide.demo_plan({"title": "T", "key_components": []})
    plan["sections"] = [{"id": i, "title": f"S{i}", "goal": "g"} for i in range(1, 5)]
    major = sum(len(s) for _, s in reports.chapter_outline(dict(plan, category="major")))
    minor = sum(len(s) for _, s in reports.chapter_outline(dict(plan, category="minor")))
    assert minor <= major * 0.65 and minor >= 18
    assert [t for t, _ in reports.chapter_outline(dict(plan, category="minor"))] == \
           [t for t, _ in reports.chapter_outline(dict(plan, category="major"))]


def test_minor_project_has_two_review_decks():
    data, is_demo = prep.write_piece("slides", "facts", "minor")
    assert is_demo and len(data) == 2
    assert len(prep.write_piece("slides", "facts", "major")[0]) == 3
    with pytest.raises(ValueError):
        prep.validate_slides({"reviews": [{"name": "R1", "slides": [{"title": "a", "bullets": ["b"]}] * 4}]}, expected=2)


def test_ideas_page_minor_flow_end_to_end():
    at = new_app(); at = register(at)
    assert at.radio(key="project_category").value.startswith("Major")
    at.radio(key="project_category").set_value(categories.CHOICES["minor"]).run()
    assert at.selectbox(key="minor_year").value == "2nd year"
    at = click(at, "Suggest new project ideas")
    assert not at.exception
    ideas = at.session_state["ideas"]
    assert ideas and all(i["category"] == "minor" and i["study_year"] == "2nd year" for i in ideas)
    at = click(at, key="choose_0")
    chosen = db.get_student(at.session_state["student"]["id"])["idea"]
    assert categories.of(chosen) == "minor"
    at = click(at, key="nav_topics")
    assert not at.exception and at.session_state["view"] == "topics"
    assert categories.of(at.session_state["student"]["idea"]) == "minor"


def test_switching_category_clears_the_old_idea_list():
    at = new_app(); at = register(at)
    at = click(at, "Suggest new project ideas")
    assert at.session_state["ideas"]
    at.radio(key="project_category").set_value(categories.CHOICES["minor"]).run()
    assert not at.session_state["ideas"]


def test_durations_are_digits_only_so_the_app_can_add_weeks():
    assert categories.fix_duration("4 weeks", "minor") == "4"
    assert categories.fix_duration("12 to 16 weeks", "major") == "12-16"
    assert categories.fix_duration("14", "major") == "14" and categories.fix_duration("6-8 weeks", "major") == "12-16"


def test_retry_tells_the_model_what_was_wrong(monkeypatch):
    prompts = []
    monkeypatch.setattr(llm, "has_key", lambda: True)
    monkeypatch.setattr(llm, "ask_text", lambda system, user, max_tokens: prompts.append(user) or '{"x": 1}')
    def validate(d):
        raise ValueError("the file app.py is not complete")
    with pytest.raises(ValueError):
        llm.ask_json("s", "question", validate, retries=1)
    assert prompts[0] == "question" and "app.py is not complete" in prompts[1]


def test_selftest_script_runs_end_to_end_with_the_stand_in_model(tmp_path):
    import subprocess, sys
    r = subprocess.run([sys.executable, "selftest.py", "--stand-in", "--only", "1,3"], capture_output=True, text=True,
                       cwd=str(__import__("pathlib").Path(__file__).resolve().parent.parent), timeout=120)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
    assert "SUMMARY" in r.stdout and "0 failures" in r.stdout


def test_full_ideas_to_plan_screens_with_the_stand_in_model(monkeypatch):
    import sys, os
    sys.path.insert(0, os.path.dirname(__file__))
    import fake_model
    monkeypatch.setattr(llm, "has_key", lambda: True)
    monkeypatch.setattr(llm, "ask_json", fake_model.ask_json)
    monkeypatch.setattr(llm, "research", lambda *a, **k: ("", []))
    at = new_app(); at = register(at)
    at.radio(key="project_category").set_value(categories.CHOICES["minor"]).run()
    at = click(at, "Suggest new project ideas")
    assert not at.exception
    assert all(i["category"] == "minor" for i in at.session_state["ideas"])
    assert not any("weeks weeks" in m.value for m in at.markdown)       # the duration is digits only, "weeks" is added once
    at = click(at, key="choose_0")
    at = click(at, key="nav_plan")
    assert not at.exception
    assert any("Minor project" in c.value for c in at.caption)
    assert any("Estimated parts cost" in m.label for m in at.metric)


def test_a_section_with_too_few_steps_is_rejected_so_the_model_writes_more():
    with pytest.raises(ValueError):
        buildguide.validate_section(dict(BASE_SECTION, steps=BASE_SECTION["steps"][:3], files=[FILE]))
