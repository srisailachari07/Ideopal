import foundation
import parts

TS = {"resources": {"results": {"products": [
    {"title": "ESP32 DevKit V1 WiFi Bluetooth Module", "price": "449.00", "url": "/products/esp32?x=1", "available": True},
    {"title": "ESP32 S3 Board", "price": "1199", "url": "/products/s3", "available": True},
    {"title": "ESP32 DevKit sold out", "price": "300", "url": "/products/o", "available": False}]}}}
RC = {"results": [{"title": "ESP32 Development Board", "price": 399, "url": "/products/e2", "available": True}]}


def test_parse_both_shapes():
    a = parts.parse_suggest("ThinkRobotics", TS)
    b = parts.parse_suggest("Robocraze", RC)
    assert len(a) == 3 and a[0]["url"] == "https://thinkrobotics.com/products/esp32"
    assert b[0]["price"] == 399 and b[0]["url"].startswith("https://robocraze.com/products")
    assert parts.parse_suggest("Robocraze", None) == []


def test_best_match_skips_unavailable_and_poor_matches():
    items = parts.parse_suggest("ThinkRobotics", TS)
    best = parts.best_matches("ESP32 DevKit board", items)
    assert [p["price"] for p in best] == [449.0]


def test_apply_live_replaces_estimate_and_keeps_failures():
    plan = {"materials": [{"item": "ESP32 DevKit", "quantity": "2", "approx_cost_inr": "250"},
                          {"item": "Weird part", "quantity": "1", "approx_cost_inr": "100"},
                          {"item": "Arduino IDE", "quantity": "1", "approx_cost_inr": "free"}]}
    rows = parts.parts_list(plan)
    rows = parts.apply_live(rows, lookup=lambda item: [{"shop": "Robocraze", "title": "x", "price": 400.0, "url": "u"}] if "ESP" in item else [])
    assert rows[0]["price_source"] == "live" and rows[0]["line_low"] == 800
    assert rows[1]["price_source"] == "estimate" and rows[1]["line_low"] == 100
    assert rows[2]["line_low"] == 0


def test_shop_failure_is_skipped():
    def boom(*a, **k):
        raise OSError("down")
    assert parts.live_prices("ESP32", fetch=boom) == []


def test_over_budget_message():
    idea = {"budget_choice": "Rs. 2,000 to 5,000"}
    assert parts.budget_limit(idea) == 5000
    assert parts.over_budget({"low": 6000, "high": 7000}, idea)
    assert parts.over_budget({"low": 4000, "high": 7000}, idea) is None
    assert parts.over_budget({"low": 9, "high": 9}, {}) is None


def test_uncovered_subtopics():
    concepts = [{"name": "Ohm's law", "explanation": "voltage current resistance", "covers": ["Ohm's law"]},
                {"name": "Series circuits", "explanation": "x", "covers": ["Series and parallel circuits"]}]
    assert foundation.uncovered_subtopics(["Ohm's law", "Series and parallel circuits"], concepts) == []
    assert foundation.uncovered_subtopics(["Kirchhoff voltage law"], concepts) == ["Kirchhoff voltage law"]


def test_intro_page_then_sign_in(monkeypatch):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("PMAI_SKIP_INTRO", raising=False)
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=30).run()
    assert not at.exception
    assert any(b.key == "intro_start" for b in at.button) and not at.text_input
    next(b for b in at.button if b.key == "intro_start").click()
    at.run()
    assert at.session_state["auth_step"] == "auth" and len(at.text_input) >= 6


def test_both_palettes_define_every_colour():
    import ui
    assert set(ui.PALETTES["light"]) == set(ui.PALETTES["dark"])
    assert "--accent:" in ui.stylesheet("dark") and "--bg:#090E1C" in ui.stylesheet("dark")
