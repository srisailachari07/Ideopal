"""Study material: diagrams, video links and the tabbed lesson screen."""
import diagrams
import buildguide
from test_app_flow import click, new_app, sign_in_and_choose
from test_stage3 import good_section, pass_all_topics


def test_diagram_is_cleaned_and_bad_ones_are_rejected():
    raw = {"title": "T", "kind": "Flow", "explain": "look", "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"},
                                                                  {"id": "", "label": "no id"}],
           "edges": [{"from": "a", "to": "b", "label": "x"}, {"from": "a", "to": "zzz"}]}
    d = diagrams.clean_diagram(raw)
    assert d["kind"] == "flow" and len(d["nodes"]) == 2 and len(d["edges"]) == 1
    assert diagrams.clean_diagram({"nodes": [{"id": "a", "label": "A"}], "edges": []}) is None
    assert diagrams.clean_diagram("nonsense") is None
    assert diagrams.clean_diagram({"nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], "edges": []}) is None


def test_diagram_text_escapes_quotes_wraps_long_labels_and_picks_direction():
    d = diagrams.clean_diagram({"title": "T", "kind": "flow",
                                "nodes": [{"id": "a", "label": 'He said "hi" and then a very long label that must wrap'},
                                          {"id": "b", "label": "B"}],
                                "edges": [{"from": "a", "to": "b", "label": "x"}]})
    text = diagrams.dot_for_diagram(d)
    assert '\\"hi\\"' in text and "\\n" in text and "rankdir=LR" in text
    tree = dict(d, kind="hierarchy")
    assert "rankdir=TB" in diagrams.dot_for_diagram(tree)
    many = dict(d, nodes=[{"id": str(i), "label": str(i)} for i in range(8)])
    assert "rankdir=TB" in diagrams.dot_for_diagram(many)


def test_video_links_are_search_links_in_the_chosen_language():
    url = diagrams.youtube_search_url("op-amp basics", "Telugu")
    assert url.startswith("https://www.youtube.com/results?search_query=")
    assert "op-amp+basics+in+Telugu" in url
    assert "in+" not in diagrams.youtube_search_url("op-amp basics", "English")
    links = dict(diagrams.channel_links("diodes", "Hindi"))
    assert "NPTEL" in links and "diodes+in+Hindi" in links["NPTEL"]
    assert all(u.startswith("https://") for _, u in diagrams.image_links("full wave rectifier waveform"))


def test_section_guide_keeps_its_diagram_and_video_phrases():
    g = good_section()
    g["diagram"] = {"title": "Build", "kind": "blocks", "explain": "e",
                    "nodes": [{"id": "a", "label": "Sensor"}, {"id": "b", "label": "Board"}],
                    "edges": [{"from": "a", "to": "b", "label": "signal"}]}
    g["video_searches"] = ["esp32 sensor tutorial", "adc explained", "x", "dropped"]
    out = buildguide.validate_section(g)
    assert out["diagram"]["nodes"][0]["label"] == "Sensor" and len(out["video_searches"]) == 3
    assert buildguide.validate_section(good_section())["diagram"] is None      # the diagram is optional


def test_lesson_screen_has_all_the_study_material():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    assert at.session_state["view"] == "lesson" and not at.exception
    assert [t.label for t in at.tabs] == ["Learn", "Diagrams", "Worked examples",
                                            "Practice and viva", "Videos", "Revision"]
    assert at.get("graphviz_chart")                                            # the diagram is drawn
    text = " ".join(m.value for m in at.markdown)
    assert "youtube.com/results" in text and "Neso+Academy" in text.replace(" ", "+") or "Neso Academy" in text
    assert "Worked examples" in "".join(t.label for t in at.tabs)
    assert any("Practice question" in e.label or "Question 1" in e.label for e in at.expander)
    assert [b for b in at.button if b.label == "Take the test"]


def test_video_language_changes_the_links():
    at = new_app()
    at = sign_in_and_choose(at)
    at = click(at, key="open_1")
    box = [s for s in at.selectbox if s.label == "Video language"][0]
    box.select("Telugu").run()
    at = box.select("Telugu").run()
    text = " ".join(m.value for m in at.markdown)
    assert "in+Telugu" in text


def test_build_section_shows_diagram_and_video_help():
    at = new_app()
    at = sign_in_and_choose(at)
    at = pass_all_topics(at)
    at = click(at, "Open my project plan and build guide")
    at = click(at, key="sec_1")
    assert not at.exception and at.get("graphviz_chart")
    assert any("Videos and pictures" in e.label for e in at.expander)
