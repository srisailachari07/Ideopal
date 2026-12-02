import grading

QS = [{"question": f"Q{i}", "options": ["a", "b", "c", "d"], "correct_index": i % 4,
       "explanation": f"E{i}", "topic_tag": "T1" if i < 5 else "T2"} for i in range(10)]


def answers_with(n_correct, wrong_from_tag=None):
    out = []
    for i, q in enumerate(QS):
        out.append(q["correct_index"] if i < n_correct else (q["correct_index"] + 1) % 4)
    return out


def test_all_correct():
    r = grading.grade(QS, answers_with(10), 50)
    assert r["score"] == 100 and r["passed"] and r["wrong"] == []


def test_exactly_pass_mark_passes():
    r = grading.grade(QS, answers_with(5), 50)
    assert r["score"] == 50 and r["passed"]


def test_below_pass_mark_fails():
    r = grading.grade(QS, answers_with(4), 50)
    assert r["score"] == 40 and not r["passed"] and len(r["wrong"]) == 6


def test_unanswered_counts_wrong():
    r = grading.grade(QS, [None] * 10, 50)
    assert r["score"] == 0 and r["wrong"][0]["your_answer"] == "(no answer)"


def test_weak_tags_from_wrong_answers():
    r = grading.grade(QS, answers_with(5), 50)  # questions 5-9 are wrong, all tagged T2
    assert r["weak_tags"] == ["T2"]


def test_default_pass_mark_is_50():
    import config
    assert config.PASS_MARK == 50
