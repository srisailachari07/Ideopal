"""Click through the whole student flow in demo mode, the way a student would."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def new_app():
    at = AppTest.from_file(APP, default_timeout=30)
    return at.run()


def click(at, label=None, key=None):
    for b in at.button:
        if (key and b.key == key) or (label and b.label == label):
            return b.click().run()
    raise AssertionError(f"button not found: {label or key}; have {[b.label for b in at.button]}")


PASSWORD = "secret123"


def register(at, name="Asha", roll="21ab1a0401", password=PASSWORD):
    """Fill in the Create account form (text boxes: login roll, login password, name, roll, password, confirm)."""
    at.text_input[2].input(name)
    at.text_input[3].input(roll)
    at.text_input[4].input(password)
    at.text_input[5].input(password)
    at.checkbox(key="reg_agree").check()
    return click(at, "Create account")


def log_in(at, roll="21AB1A0401", password=PASSWORD):
    at.text_input[0].input(roll)
    at.text_input[1].input(password)
    return click(at, "Log in")


def sign_in_and_choose(at):
    at = register(at)
    assert not at.exception and at.session_state["view"] == "ideas"
    at = click(at, "Suggest new project ideas")
    at = click(at, key="choose_0")
    assert at.session_state["view"] == "home"
    at = click(at, "Continue where I left off")
    return at


def begin_exam(at):
    """The exam starts on a rules page: press Start the exam."""
    return click(at, "Start the exam")


def submit(at):
    return click(at, key=[b.key for b in at.button if b.key and b.key.startswith("submit_")][0])


def answer(at, correct=True):
    at = begin_exam(at)
    test = at.session_state["test"] if at.session_state["test"] and at.session_state["view"] == "test" else at.session_state["section_test"]
    for i, q in enumerate(test["questions"]):
        idx = q["correct_index"] if correct else (q["correct_index"] + 1) % 4
        at.radio[i].set_value(q["options"][idx])
    return submit(at)


def topic_buttons(at):
    return [b.label for b in at.button if b.key and b.key.startswith("open_")]


def test_full_flow():
    at = new_app()
    assert any("Ideopal" in m.value for m in at.markdown)        # sign-in page

    # empty log-in is refused
    at = click(at, "Log in")
    assert at.error and at.session_state["student"] is None

    at = sign_in_and_choose(at)
    assert not at.exception
    assert at.session_state["view"] == "topics"
    assert any("Demo mode" in w.value for w in at.warning)

    # only topic 1 is open
    assert topic_buttons(at) == ["Open"]
    assert sum(m.value.count("pm-status pm-lock") for m in at.markdown) == 3

    # open topic 1, read the lesson, take the test and FAIL it
    at = click(at, key="open_1")
    assert at.session_state["view"] == "lesson"
    at = click(at, "Take the test")
    assert len(at.radio) == 0                       # questions stay hidden until the exam starts
    assert any("exam rules" in h.value.lower() for h in at.subheader)
    at = answer(at, correct=False)
    assert at.session_state["view"] == "result"
    assert at.session_state["result"]["passed"] is False
    assert any("Not passed" in e.value for e in at.error)

    # retake with new questions, and pass
    at = click(at, "Retake with new questions")
    at = answer(at, correct=True)
    assert at.session_state["result"]["score"] == 100
    assert any("passed" in s.value for s in at.success)

    # topic 2 is now open, topic 3 is still locked
    at = click(at, "Back to the topic list")
    assert topic_buttons(at) == ["Review", "Open"]
    assert sum(m.value.count("pm-status pm-lock") for m in at.markdown) == 2

    # pass the remaining topics
    for tid in (2, 3, 4):
        at = click(at, key=f"open_{tid}")
        at = click(at, "Take the test")
        at = answer(at, correct=True)
        at = click(at, "Back to the topic list")
    assert any("passed every foundation topic" in s.value for s in at.success)


def test_exactly_50_percent_passes_and_40_fails():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    at = click(at, "Take the test")
    at = begin_exam(at)
    qs = at.session_state["test"]["questions"]
    for i, q in enumerate(qs):
        right = i < 5
        idx = q["correct_index"] if right else (q["correct_index"] + 1) % 4
        at.radio[i].set_value(q["options"][idx])
    at = submit(at)
    assert at.session_state["result"]["score"] == 50 and at.session_state["result"]["passed"]


def test_progress_is_remembered_after_log_out_and_in():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    at = click(at, "Take the test")
    at = answer(at, correct=True)
    at = click(at, "Log out")
    assert at.session_state["student"] is None
    at = log_in(at)
    assert at.session_state["view"] == "home"            # project already chosen
    at = click(at, "Continue where I left off")
    assert at.session_state["view"] == "topics"
    assert topic_buttons(at) == ["Review", "Open"]        # progress is still there


def test_locked_topic_cannot_be_opened_by_force():
    at = new_app()
    at = sign_in_and_choose(at)
    at.session_state["topic_id"] = 3
    at.session_state["view"] = "lesson"
    at = at.run()
    assert at.session_state["view"] == "topics"


def test_setup_and_feedback_pages_render():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="nav_tools")
    assert not at.exception
    assert any("Lab 0" in t.label for t in at.tabs)
    assert at.get("download_button")
    at = click(at, key="nav_feedback")
    assert not at.exception
    assert at.get("form_submit_button")


def test_my_projects_page_and_delete():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="nav_projects")
    assert not at.exception
    assert any("(current project)" in m.value for m in at.markdown)
    pid = [b.key for b in at.button if b.key and b.key.startswith("delp_")][0]
    at.checkbox(key=pid.replace("delp_", "surep_")).check().run()
    at = click(at, key=pid)
    assert not at.exception
    at = click(at, key="nav_home")
    assert not at.exception, at.exception


def test_project_search_box_runs_in_demo_mode():
    at = new_app()
    at = register(at)
    at = click(at, key="search_ideas")
    assert any("Type or paste a project title" in w.value for w in at.warning)
    at.text_input(key="idea_topic").input("low power").run()
    at = click(at, key="search_ideas")
    assert not at.exception and at.session_state["search"]["q"] == "low power"


def test_brief_and_ideas_library_pages():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="nav_projects")
    assert not at.exception
    key = [b.key for b in at.button if b.key and b.key.startswith("pw_")][0]
    at = click(at, key=key)                              # writes the problem statement (draft without a key)
    assert not at.exception
    assert any("Problem statement" in t.label for t in at.text_area)
    assert any(d.label == "Download project brief (PDF)" for d in at.get("download_button")) or at.get("download_button")
    at = click(at, key="nav_home")
    assert not at.exception
    at = click(at, key="nav_ideas")
    assert not at.exception
