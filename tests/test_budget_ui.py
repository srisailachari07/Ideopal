"""Budget ranges that fit the domain, idea style, and a cleaner left menu."""
import json

import agent
import budgets
import llm
from test_app_flow import click, new_app, register, sign_in_and_choose


def test_budget_choices_follow_the_domain():
    assert budgets.kind_of("CSE / IT", "Machine Learning") == "software"
    assert budgets.kind_of("CSE / IT", "Internet of Things Applications") == "electronics"
    assert budgets.kind_of("ECE", "Embedded Systems") == "electronics"
    assert budgets.kind_of("ECE", "Digital Signal Processing") == "software"
    assert budgets.kind_of("ECE", "VLSI Design and Verification") == "software"
    assert budgets.kind_of("ECE", "Internet of Things (IoT)") == "electronics"
    assert budgets.kind_of("Mechanical", "Robotics and Mechatronics") == "heavy"
    assert budgets.kind_of("Civil", "Structural Analysis and Design") == "heavy"
    kind, choices, default = budgets.budget_options("Civil", "Water Resources and Irrigation")
    assert any("1,00,000" in c for c in choices) and 0 <= default < len(choices)
    assert budgets.budget_options("CSE / IT", "Machine Learning")[1][0].startswith("Software only")


def test_every_domain_gets_sensible_choices():
    data = json.load(open("branches.json"))
    for branch, domains in data.items():
        for domain in domains:
            kind, choices, default = budgets.budget_options(branch, domain)
            assert kind in budgets.OPTIONS and len(choices) >= 5 and default < len(choices)


def test_budget_and_style_reach_the_idea_writer(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    seen = {}

    def fake(system, user, max_tokens=3000, json_mode=True):
        seen["user"] = user
        return json.dumps({"ideas": [{"title": "x"}]})
    monkeypatch.setattr(llm, "ask_text", fake)
    agent.generate_ideas("ECE", "Embedded Systems", budget="Rs. 2,000 to Rs. 5,000", num_ideas=1,
                         style="Brand-new and innovative")
    assert "Rs. 2,000 to Rs. 5,000" in seen["user"] and "stay inside this" in seen["user"]
    assert "new and different" in seen["user"]


def test_ideas_screen_has_a_budget_range_that_changes_with_the_domain():
    at = new_app()
    at = register(at)
    box = [s for s in at.selectbox if s.label == "Your budget range"][0]
    assert box.options[0] in ("Under Rs. 2,000", "Software only (free tools)") and len(box.options) >= 5
    assert [r for r in at.radio if r.label == "What kind of ideas do you want?"][0].options == budgets.STYLES
    domain_box = [s for s in at.selectbox if s.label == "Your domain"][0]
    at = domain_box.select("Digital Signal Processing").run()
    box = [s for s in at.selectbox if s.label == "Your budget range"][0]
    assert box.options[0].startswith("Software only")


def test_the_chosen_budget_is_sent_when_ideas_are_requested(monkeypatch):
    seen = {}
    real = agent.generate_ideas

    def spy(*args, **kwargs):
        seen["budget"], seen["style"] = args[3], kwargs.get("style")
        return real(*args, **kwargs)
    monkeypatch.setattr(agent, "generate_ideas", spy)
    at = new_app()
    at = register(at)
    [s for s in at.selectbox if s.label == "Your budget range"][0].select("Rs. 5,000 to Rs. 10,000").run()
    at = click(at, "Suggest new project ideas")
    assert seen["budget"] == "Rs. 5,000 to Rs. 10,000" and seen["style"] == "A mix of both"


def test_left_menu_has_no_ai_label_and_has_the_new_ideas_link():
    at = new_app()
    at = sign_in_and_choose(at)
    side = " ".join(str(getattr(e, "value", "")) for e in at.sidebar.caption) + \
        " ".join(b.label for b in at.sidebar.button)
    assert "Gemini" not in side and "AI:" not in side
    assert any(b.label == "Project ideas" for b in at.sidebar.button)
