"""
grading.py - grades a test IN CODE, using the stored answer key.

The model never grades. It only writes the questions. This keeps marks fair and repeatable.
"""

import config

LETTERS = "ABCD"


def grade(questions, answers, pass_mark=None):
    """questions: list of question dicts. answers: list with the chosen option index (0-3) or None.

    Returns a dict with the score, pass or fail, and the questions that were answered wrongly.
    """
    if pass_mark is None:
        pass_mark = config.PASS_MARK
    total = len(questions)
    correct = 0
    wrong = []
    for i, q in enumerate(questions):
        chosen = answers[i] if i < len(answers) else None
        if chosen == q["correct_index"]:
            correct += 1
        else:
            wrong.append({
                "number": i + 1,
                "question": q["question"],
                "your_answer": q["options"][chosen] if chosen is not None else "(no answer)",
                "correct_answer": q["options"][q["correct_index"]],
                "explanation": q.get("explanation", ""),
                "topic_tag": q.get("topic_tag", ""),
                "diagram": q.get("diagram"),
            })
    score = round(100 * correct / total) if total else 0
    weak_tags = sorted({w["topic_tag"] for w in wrong if w["topic_tag"]})
    return {"score": score, "correct": correct, "total": total,
            "passed": score >= pass_mark, "wrong": wrong, "weak_tags": weak_tags}
