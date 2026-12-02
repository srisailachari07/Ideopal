"""Passwords, the home page, more ideas, and the backup web search."""
import json
from datetime import datetime, timedelta

import pytest

import agent
import auth
import db
import llm
import websearch
from test_app_flow import PASSWORD, click, log_in, new_app, register, sign_in_and_choose


# ---------------- passwords ----------------
def test_password_is_not_stored_and_login_works():
    s, err = db.create_account("Asha", "21ab1a0401", "secret123")
    assert err is None and s["roll_no"] == "21AB1A0401" and "password_hash" not in s
    with db.connect() as con:
        row = con.execute("SELECT password_hash, salt FROM students").fetchone()
    assert "secret123" not in row["password_hash"] and len(row["salt"]) == 32
    ok, err = db.login(" 21AB1A0401 ", "secret123")
    assert ok["id"] == s["id"] and err is None


def test_wrong_password_and_unknown_roll_give_the_same_message():
    db.create_account("Asha", "R1", "secret123")
    _, e1 = db.login("R1", "nope-nope")
    _, e2 = db.login("NOBODY", "secret123")
    assert e1 == e2 == "Wrong roll number or password."


def test_account_locks_after_five_wrong_passwords_then_opens_again():
    db.create_account("Asha", "R1", "secret123")
    for _ in range(auth.MAX_FAILS):
        student, err = db.login("R1", "wrong-pass")
    assert student is None and "locked" in err
    student, err = db.login("R1", "secret123")            # even the right password is refused while locked
    assert student is None and "Too many" in err
    with db.connect() as con, con:
        con.execute("UPDATE students SET locked_until = ?", ((datetime.now() - timedelta(minutes=1)).isoformat(),))
    student, err = db.login("R1", "secret123")
    assert student and err is None


def test_second_account_with_same_roll_is_refused():
    db.create_account("Asha", "R1", "secret123")
    s, err = db.create_account("Someone Else", "r1", "other-pass")
    assert s is None and "already has an account" in err
    assert db.login("R1", "secret123")[0] is not None      # the real owner is unaffected


def test_old_account_without_password_can_be_claimed_only_with_the_same_name():
    old = db.get_or_create_student("Kammara Srisailachari", "203N1A0420")      # made before passwords existed
    student, err = db.login("203N1A0420", "anything")
    assert student is None and "no password" in err.lower() or "before passwords" in err
    s, err = db.create_account("Someone Else", "203N1A0420", "secret123")
    assert s is None and "different name" in err
    s, err = db.create_account("kammara  srisailachari", "203N1A0420", "secret123")
    assert err is None and s["id"] == old["id"]


def test_old_database_gets_the_new_columns(tmp_path, monkeypatch):
    import sqlite3
    import config
    path = str(tmp_path / "old.db")
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE students (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, "
                "roll_no TEXT NOT NULL UNIQUE, branch TEXT, domain TEXT, idea_json TEXT)")
    con.execute("INSERT INTO students (name, roll_no) VALUES ('Asha', 'R9')")
    con.commit()
    con.close()
    monkeypatch.setattr(config, "DB_PATH", path)
    db.init_db()
    s, err = db.create_account("Asha", "R9", "secret123")
    assert err is None and s["name"] == "Asha"


def test_password_rules():
    assert auth.check_new_password("abc", "abc")
    assert auth.check_new_password("secret123", "different")
    assert auth.check_new_password("secret123", "secret123") is None
    assert auth.check_roll("bad roll!") and auth.check_roll("203n1a0420") is None


# ---------------- the screens ----------------
def test_login_screen_flow():
    at = new_app()
    at = register(at, password="secret123")
    assert at.session_state["student"]["roll_no"] == "21AB1A0401"
    at = click(at, "Log out")
    at = log_in(at, password="wrong-wrong")
    assert at.session_state["student"] is None and any("Wrong" in e.value for e in at.error)
    at = log_in(at, password="secret123")
    assert at.session_state["student"] is not None


def test_registration_checks():
    at = new_app()
    at.text_input[2].input("Asha")
    at.text_input[3].input("21AB1A0401")
    at.text_input[4].input("secret123")
    at.text_input[5].input("different")
    at.checkbox(key="reg_agree").check()
    at = click(at, "Create account")
    assert any("do not match" in e.value for e in at.error) and at.session_state["student"] is None


def test_other_student_cannot_see_my_project():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, "Log out")
    at = log_in(at, password="not-my-password")
    assert at.session_state["student"] is None
    assert not [m for m in at.markdown if "Demo idea" in m.value]


def test_home_shows_journey_and_continue_button():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, "Home")
    assert at.session_state["view"] == "home" and not at.exception
    assert any("Your project:" in m.value for m in at.markdown)
    at = click(at, "Continue where I left off")
    assert at.session_state["view"] == "topics"


def test_idea_cards_show_what_the_project_needs():
    at = new_app()
    at = register(at)
    at = click(at, "Suggest new project ideas")
    text = " ".join(m.value for m in at.markdown)
    assert "You will need" in text and "Sample part A" in text and "Skills" in text


def test_slider_goes_to_twenty_and_is_not_hidden():
    at = new_app()
    at = register(at)
    s = [x for x in at.slider if "How many ideas" in x.label][0]
    assert s.max == 20 and s.value == 10


# ---------------- ideas: batches, backup search ----------------
def idea(n):
    return {"title": f"Idea {n}", "problem": "p", "novelty": "n", "key_components": ["a"],
            "difficulty": "Easy", "estimated_cost_inr": "100", "outcome": "o"}


def test_fifteen_ideas_come_in_batches_without_repeats(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    calls, counter = [], iter(range(1000))

    def fake(system, user, max_tokens=3000, json_mode=True):
        calls.append(user)
        n = int(user.split("Suggest ")[1].split(" ")[0])
        out = [idea(next(counter)) for _ in range(n)]
        out.append(idea(0))                       # a repeat that must be dropped
        return json.dumps({"ideas": out})

    monkeypatch.setattr(llm, "ask_text", fake)
    seen = []
    ideas, mode = agent.generate_ideas("ECE", "IoT", num_ideas=15, progress=lambda d, w: seen.append((d, w)))
    assert len(calls) == 3 and len(ideas) == 15
    assert len({i["title"] for i in ideas}) == 15
    assert seen[-1] == (15, 15)
    assert "Idea 0" in calls[1]                    # later batches are told what to avoid


def test_more_ideas_avoid_the_ones_already_shown(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    seen = {}

    def fake(system, user, max_tokens=3000, json_mode=True):
        seen["user"] = user
        return json.dumps({"ideas": [idea(1), idea(2)]})

    monkeypatch.setattr(llm, "ask_text", fake)
    ideas, _ = agent.generate_ideas("ECE", "IoT", num_ideas=2, avoid_titles=["Idea 1"])
    assert [i["title"] for i in ideas] == ["Idea 2"] and "Idea 1" in seen["user"]


def test_a_failing_later_batch_keeps_earlier_ideas(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    state = {"n": 0}

    def fake(system, user, max_tokens=3000, json_mode=True):
        state["n"] += 1
        if state["n"] > 1:
            raise RuntimeError("busy")
        return json.dumps({"ideas": [idea(i) for i in range(6)]})

    monkeypatch.setattr(llm, "ask_text", fake)
    ideas, _ = agent.generate_ideas("ECE", "IoT", num_ideas=12)
    assert len(ideas) == 6


def test_validate_ideas_fills_missing_fields():
    out = agent.validate_ideas({"ideas": [{"title": "T"}, {"nope": 1}, "bad"]})
    assert len(out) == 1 and out[0]["materials_needed"] == [] and out[0]["problem"] == ""
    with pytest.raises(ValueError):
        agent.validate_ideas({"ideas": []})


def test_backup_search_is_used_when_google_search_fails(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")

    def failing_research(question, max_tokens=2000, error_out=None):
        error_out.append("Google API error 429: quota")
        return "", []

    monkeypatch.setattr(llm, "research", failing_research)
    monkeypatch.setattr(websearch, "search", lambda topic: (
        "- A paper (arXiv, 2026): did x", [{"title": "A paper", "url": "https://arxiv.org/abs/1"}], []))
    seen = {}

    def fake(system, user, max_tokens=3000, json_mode=True):
        seen["user"] = user
        return json.dumps({"ideas": [idea(1)]})

    monkeypatch.setattr(llm, "ask_text", fake)
    info = {}
    agent.generate_ideas("ECE", "IoT", num_ideas=1, use_web=True, info=info)
    assert info["web_used"] == "arxiv/github" and "A paper" in seen["user"]
    assert "429" in info["web_error"] and info["sources"][0]["url"].startswith("https://arxiv")


def test_when_every_search_fails_the_reason_is_reported(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setattr(llm, "research", lambda q, max_tokens=2000, error_out=None: (error_out.append("quota"), ("", []))[1])
    monkeypatch.setattr(websearch, "search", lambda topic: ("", [], ["arXiv: blocked", "GitHub: blocked"]))
    monkeypatch.setattr(llm, "ask_text", lambda *a, **k: json.dumps({"ideas": [idea(1)]}))
    info = {}
    ideas, _ = agent.generate_ideas("ECE", "IoT", num_ideas=1, use_web=True, info=info)
    assert ideas and info["web_used"] == "none"
    assert "quota" in info["web_error"] and "arXiv: blocked" in info["web_error"]


ARXIV_XML = b"""<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
 <entry><id>http://arxiv.org/abs/2601.00001v1</id><published>2026-01-05T00:00:00Z</published>
  <title>  A New VLSI   Method </title><summary>We built a thing that does stuff.</summary></entry>
 <entry><id>http://arxiv.org/abs/2601.00002v1</id><published>2026-01-04T00:00:00Z</published>
  <title>Second paper</title><summary>More.</summary></entry>
 <entry><id>http://arxiv.org/abs/2601.00003v1</id><published>2026-01-03T00:00:00Z</published>
  <title>Third paper</title><summary>More.</summary></entry>
</feed>"""

GITHUB_JSON = json.dumps({"items": [{"full_name": "a/b", "html_url": "https://github.com/a/b",
                                     "description": "A project", "pushed_at": "2026-02-01T00:00:00Z"}]}).encode()


def test_backup_search_reads_arxiv_and_github(monkeypatch):
    def fake_get(url, timeout=20):
        return ARXIV_XML if "arxiv" in url else GITHUB_JSON
    monkeypatch.setattr(websearch, "_get", fake_get)
    notes, sources, errors = websearch.search("VLSI Design and Verification")
    assert errors == [] and len(sources) == 4
    assert "A New VLSI Method (arXiv, 2026)" in notes and "a/b (GitHub, 2026)" in notes
    assert sources[0]["url"] == "http://arxiv.org/abs/2601.00001v1"


def test_backup_search_never_raises(monkeypatch):
    def boom(url, timeout=20):
        raise OSError("no internet")
    monkeypatch.setattr(websearch, "_get", boom)
    notes, sources, errors = websearch.search("anything")
    assert notes == "" and sources == [] and len(errors) == 2


def test_a_stuck_idea_search_ends_with_a_clear_message_not_endless_spinning(monkeypatch):
    import time
    import agent, config
    monkeypatch.setattr(config, "IDEAS_TIME_LIMIT", 1)
    monkeypatch.setattr(agent, "generate_ideas", lambda *a, **k: time.sleep(4))
    at = new_app()
    at = register(at)
    t = time.time()
    at = click(at, "Suggest new project ideas")
    assert time.time() - t < 4
    assert any("taking too long" in e.value for e in at.error)
