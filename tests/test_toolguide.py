"""Software tools guide: every branch and domain has tools, links are https, steps exist, nothing repeats."""
import json
from pathlib import Path

import toolguide as tg
import ui

BRANCHES = json.loads((Path(__file__).parent.parent / "branches.json").read_text())


def test_all_tool_entries_are_complete():
    for key, t in tg.TOOLS.items():
        assert t["url"].startswith(("https://", "http://")), key
        assert t["name"] and t["what"] and t["steps"] and t["cost"], key


def test_every_reference_points_at_a_real_tool():
    groups = [tg.EVERYONE] + list(tg.BRANCH_TOOLS.values()) + [ids for _, ids in tg.DOMAIN_RULES] + [tg.DEFAULT_DOMAIN_TOOLS]
    for g in groups:
        for i in g:
            assert i in tg.TOOLS, i


def test_every_branch_and_domain_gets_tools():
    assert set(BRANCHES) == set(tg.BRANCH_TOOLS)
    for branch, domains in BRANCHES.items():
        for d in domains:
            assert tg.matches_any_rule(d), d
            first, second, third = tg.plan_for(branch, d)
            assert first and second and third, (branch, d)
            ids = [t["id"] for t in first + second + third]
            assert len(ids) == len(set(ids)), (branch, d)      # a tool is listed once only


def test_text_download_has_links_and_steps():
    txt = tg.as_text("ECE", "VLSI Design and Verification")
    assert "vivado" in txt.lower() and "https://" in txt and "1. " in txt and "python --version" in txt


def test_hero_has_no_dashes_beside_the_headline():
    h = ui.hero_html()
    assert "<svg" not in h and "<line" not in h and "Build your project" in h


def test_script_loader_works_on_new_and_old_streamlit(monkeypatch):
    calls = []
    monkeypatch.setattr(ui.st, "iframe", lambda doc, height=0: calls.append(("iframe", height)), raising=False)
    ui.run_script("<script></script>")
    assert calls == [("iframe", 1)]
    monkeypatch.delattr(ui.st, "iframe", raising=False)
    import streamlit.components.v1 as c
    seen = []
    monkeypatch.setattr(c, "html", lambda doc, height=0: seen.append(height))
    ui.run_script("<script></script>")
    assert seen == [0]


def test_plan_software_lines_match_tools_or_fall_back_to_a_search_link():
    assert tg.match("Arduino IDE - for flashing firmware onto ESP32 boards")[0] == "arduino"
    assert "vscode" in tg.match("VS Code - Python development environment for Raspberry Pi gateway")
    assert "mqtt" in tg.match("Mosquitto MQTT Broker - lightweight message broker")
    assert "tensorflow" in tg.match("TensorFlow and TensorFlow Lite - machine learning libraries")
    assert tg.match("Some Unknown Tool - does things") == []
    url = tg.search_url("Some Unknown Tool - does things")
    assert url.startswith("https://www.google.com/search?q=Some+Unknown+Tool")
    assert tg.short_name("Arduino IDE - for flashing") == "Arduino IDE"


# ---- foundations are kept per project, not per domain ------------------------------------------------------
import categories
import db


def test_each_project_idea_has_its_own_foundation_key():
    a = {"title": "Solar Acoustic Node", "category": "major"}
    b = {"title": "Smart Irrigation Controller", "category": "major"}
    ka, kb = categories.foundation_domain("IoT", a), categories.foundation_domain("IoT", b)
    assert ka != kb and ka == categories.foundation_domain("IoT", dict(a))      # stable for the same project
    assert categories.prompt_domain(ka) == "IoT" and categories.clean_domain(ka) == "IoT"
    m = categories.foundation_domain("IoT", {"title": "Smart Irrigation Controller", "category": "minor"})
    assert m != kb and categories.is_minor_domain(m) and categories.clean_domain(m) == "IoT"
    assert categories.foundation_domain("IoT", {}) == "IoT"                      # no idea chosen yet


def test_old_progress_goes_to_the_current_project_once_and_new_projects_start_fresh(tmp_path, monkeypatch):
    monkeypatch.setattr(db.config, "DB_PATH", str(tmp_path / "t.db"))
    db.init_db()
    s = db.get_or_create_student("Asha", "21AB1A0499")
    old = "IoT"
    db.save_syllabus(old, {"topics": [{"id": 1, "title": "T"}]})
    db.save_attempt(s["id"], old, 1, [], [], 5, True)
    first = categories.foundation_domain("IoT", {"title": "Project A", "category": "major"})
    second = categories.foundation_domain("IoT", {"title": "Project B", "category": "major"})
    assert db.adopt_old_foundations(s["id"], old, first) is True
    assert db.topic_stats(s["id"], first)[1]["passed"] and not db.topic_stats(s["id"], old)
    assert db.load_syllabus(first) and db.load_syllabus(old)                       # syllabus copied, not taken away
    assert db.adopt_old_foundations(s["id"], old, second) is False                 # nothing left to move
    assert db.topic_stats(s["id"], second) == {} and db.load_syllabus(second) is None
