import json
import sys
import types

import pytest

import db
import foundation
import llm


def good_syllabus():
    return {"topics": [{"title": f"T{i}", "why_it_matters": "w", "subtopics": ["a", "b", "c"]} for i in range(6)]}


def good_test(n=10):
    return {"questions": [{"question": f"Q{i}", "options": ["a", "b", "c", "d"], "correct_index": i % 4,
                           "explanation": "e", "topic_tag": "t"} for i in range(n)]}


# ---- validators ---------------------------------------------------------
def test_syllabus_gets_numbered_topics():
    out = foundation.validate_syllabus(good_syllabus())
    assert [t["id"] for t in out["topics"]] == [1, 2, 3, 4, 5, 6]


@pytest.mark.parametrize("bad", [{}, {"topics": []}, {"topics": [{"title": ""}] * 5}, {"topics": "x"}])
def test_bad_syllabus_rejected(bad):
    with pytest.raises(ValueError):
        foundation.validate_syllabus(bad)


def test_test_validator_trims_extra_questions():
    assert len(foundation.make_validate_test(10)(good_test(12))) == 10


@pytest.mark.parametrize("mutate", [
    lambda d: d["questions"].pop(),                                   # too few
    lambda d: d["questions"][0].update(options=["a", "b", "c"]),      # 3 options
    lambda d: d["questions"][0].update(correct_index=4),              # out of range
    lambda d: d["questions"][0].update(correct_index="2"),            # not a number
    lambda d: d["questions"][0].update(question=""),                  # empty
])
def test_bad_tests_rejected(mutate):
    d = good_test(10)
    mutate(d)
    with pytest.raises(ValueError):
        foundation.make_validate_test(10)(d)


def test_extract_json_handles_fences_and_text():
    assert llm.extract_json('Here you go:\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        llm.extract_json("no json here")


# ---- demo mode ---------------------------------------------------------
def test_demo_mode_without_key_and_not_saved():
    syl, mode = foundation.get_syllabus("ECE", "Embedded Systems")
    assert mode == "demo" and len(syl["topics"]) == 4
    assert db.load_syllabus("Embedded Systems") is None          # demo is never saved
    qs, mode = foundation.make_test("ECE", "Embedded Systems", syl["topics"][0], foundation.demo_lesson(syl["topics"][0]))
    assert mode == "demo" and len(qs) == 10


# ---- live mode (model replaced by a fake) --------------------------------
def test_syllabus_is_saved_and_model_called_only_once(monkeypatch):
    calls = []

    def fake(system, user, validate, **kw):
        calls.append(1)
        return validate(good_syllabus())
    monkeypatch.setattr(llm, "ask_json", fake)
    s1, m1 = foundation.get_syllabus("ECE", "VLSI")
    s2, m2 = foundation.get_syllabus("ECE", "VLSI")
    assert (m1, m2) == ("live", "saved") and s1 == s2 and len(calls) == 1


def test_lesson_is_saved(monkeypatch):
    demo = foundation.demo_lesson({"title": "T"})
    part_a = {k: demo[k] for k in ("overview", "concepts", "glossary")}
    part_b = {k: v for k, v in demo.items() if k not in part_a and k not in ("version", "partial")}
    calls = []

    def fake(system, user, validate, **kw):
        calls.append(1)
        return validate(part_a if system is foundation.LESSON_A_SYSTEM else part_b)
    monkeypatch.setattr(llm, "ask_json", fake)
    topic = {"id": 1, "title": "T", "subtopics": []}
    lesson, m1 = foundation.get_lesson("ECE", "VLSI", topic)
    _, m2 = foundation.get_lesson("ECE", "VLSI", topic)
    assert (m1, m2) == ("live", "saved") and len(calls) == 2          # two parts, written once
    assert lesson["concepts"] and lesson["diagrams"] and lesson["worked_examples"] and lesson["practice"]


def test_if_part_two_fails_part_one_is_kept(monkeypatch):
    demo = foundation.demo_lesson({"title": "T"})
    part_a = {k: demo[k] for k in ("overview", "concepts", "glossary")}
    part_b = {k: v for k, v in demo.items() if k not in part_a and k not in ("version", "partial")}
    state = {"fail": True, "a_calls": 0}

    def fake(system, user, validate, **kw):
        if system is foundation.LESSON_A_SYSTEM:
            state["a_calls"] += 1
            return validate(part_a)
        if state["fail"]:
            raise RuntimeError("busy")
        return validate(part_b)
    monkeypatch.setattr(llm, "ask_json", fake)
    topic = {"id": 1, "title": "T", "subtopics": []}
    import pytest
    with pytest.raises(RuntimeError):
        foundation.get_lesson("ECE", "VLSI", topic)
    assert db.load_lesson("VLSI", 1)["partial"] is True
    state["fail"] = False
    lesson, mode = foundation.get_lesson("ECE", "VLSI", topic)
    assert mode == "live" and state["a_calls"] == 1                    # part one was not written again


def test_an_old_short_lesson_is_replaced_by_the_full_guide(monkeypatch):
    db.save_lesson("VLSI", 1, {"explanation": "old", "worked_example": "", "key_points": ["k"]})
    demo = foundation.demo_lesson({"title": "T"})
    part_a = {k: demo[k] for k in ("overview", "concepts", "glossary")}
    part_b = {k: v for k, v in demo.items() if k not in part_a and k not in ("version", "partial")}
    monkeypatch.setattr(llm, "ask_json", lambda s, u, validate, **kw: validate(part_a if s is foundation.LESSON_A_SYSTEM else part_b))
    lesson, mode = foundation.get_lesson("ECE", "VLSI", {"id": 1, "title": "T", "subtopics": []})
    assert mode == "live" and "concepts" in lesson


def test_test_covers_every_concept_and_grows_with_the_lesson(monkeypatch):
    seen = {}

    def fake(system, user, validate, **kw):
        seen.update(system=system, user=user)
        return validate(good_test(12))
    monkeypatch.setattr(llm, "ask_json", fake)
    lesson = foundation.demo_lesson({"title": "T"})
    lesson["concepts"] = lesson["concepts"] * 2                         # six concepts
    qs, _ = foundation.make_test("ECE", "VLSI", {"id": 1, "title": "T", "subtopics": []}, lesson)
    assert len(qs) == 12 and "Number of questions: 12" in seen["user"]
    assert "at least one question for every concept" in seen["system"]
    assert "WORKED EXAMPLE" in seen["user"] and "CONCEPT: Sample concept 1" in seen["user"]
    assert foundation.default_question_count({"concepts": lesson["concepts"] * 5}) == 15
    assert foundation.default_question_count(foundation.demo_lesson({"title": "T"})) == 10


def test_lesson_validators_reject_thin_material():
    import pytest
    demo = foundation.demo_lesson({"title": "T"})
    with pytest.raises(ValueError):
        foundation.validate_lesson_a({"overview": demo["overview"], "concepts": demo["concepts"][:2]})
    bad = {k: demo[k] for k in ("diagrams", "worked_examples", "summary", "practice")}
    bad["diagrams"] = [{"title": "x", "nodes": [{"id": "a", "label": "A"}], "edges": []}]
    with pytest.raises(ValueError):
        foundation.validate_lesson_b(bad)


def test_each_test_is_new(monkeypatch):
    seen = []

    def fake(system, user, validate, **kw):
        seen.append(user)
        return validate(good_test(10))
    monkeypatch.setattr(llm, "ask_json", fake)
    lesson = {"explanation": "text", "worked_example": "", "key_points": ["k"]}      # an older, shorter lesson still works
    foundation.make_test("ECE", "VLSI", {"id": 1, "title": "T", "subtopics": []}, lesson)
    foundation.make_test("ECE", "VLSI", {"id": 1, "title": "T", "subtopics": []}, lesson)
    assert len(seen) == 2   # a test is generated on every attempt, never cached


# ---- retry on a badly formed reply --------------------------------------
def _fake_anthropic(replies):
    it = iter(replies)

    class Msg:
        def __init__(self, text):
            self.content = [types.SimpleNamespace(text=text)]

    class Client:
        def __init__(self, *a, **k):
            self.messages = types.SimpleNamespace(create=lambda **kw: Msg(next(it)))
    return types.SimpleNamespace(Anthropic=Client)


def test_llm_retries_once_then_succeeds(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setitem(sys.modules, "anthropic", _fake_anthropic(["not json", json.dumps(good_syllabus())]))
    out = llm.ask_json("s", "u", foundation.validate_syllabus)
    assert len(out["topics"]) == 6


def test_llm_gives_up_after_one_retry(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setitem(sys.modules, "anthropic", _fake_anthropic(["bad", "still bad"]))
    with pytest.raises(ValueError):
        llm.ask_json("s", "u", foundation.validate_syllabus)


def test_api_key_is_read_from_api_key_txt(tmp_path, monkeypatch):
    import importlib
    import config
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    (tmp_path / "api_key.txt").write_text("sk-test-123\n", encoding="utf-8")
    config._load_api_key()
    import os
    assert os.environ["ANTHROPIC_API_KEY"] == "sk-test-123"
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
