"""
verify.py - a second, independent AI pass that solves each test question WITHOUT seeing the answer key.

If the solver and the key disagree, the question is probably flawed (a wrong key, or two right answers), so it is dropped.
The check is best-effort: if it fails, is switched off, or would throw away too many questions, the test is used as it is.
"""

import math

import config
import llm

SYSTEM = """You are a strict examiner. Solve each multiple-choice question yourself.
Reply ONLY with JSON: {"answers": [{"number": 1, "choice": 0}]}
choice is the index (0 to 3) of the single correct option. Use null if no option is correct, more than one is correct,
or the question cannot be answered from the text."""


def _validate(data):
    out = {}
    for a in data.get("answers", []):
        try:
            number = int(a["number"])
        except (KeyError, TypeError, ValueError):
            continue
        choice = a.get("choice")
        out[number] = choice if isinstance(choice, int) and 0 <= choice <= 3 else None
    if not out:
        raise ValueError("no answers")
    return out


def check_questions(questions):
    """Return (kept questions, number dropped). Questions with a diagram are kept as they are (the solver cannot see them)."""
    if not config.VERIFY_ANSWER_KEYS or not llm.has_key() or not questions:
        return questions, 0
    lines = []
    for i, q in enumerate(questions, 1):
        opts = "\n".join(f"  {chr(65 + k)}. {o}" for k, o in enumerate(q["options"]))
        lines.append(f"Question {i}: {q['question']}\n{opts}")
    try:
        solved = llm.ask_json(SYSTEM, "\n\n".join(lines), _validate, max_tokens=1200, retries=0)
    except Exception as error:                      # never let the check break a test
        llm.log(f"answer-key check skipped: {str(error)[:120]}")
        return questions, 0
    kept, dropped = [], 0
    for i, q in enumerate(questions, 1):
        if q.get("diagram") or solved.get(i, q["correct_index"]) == q["correct_index"]:
            kept.append(q)
        else:
            dropped += 1
    if len(kept) < max(5, math.ceil(0.7 * len(questions))):
        return questions, 0                          # too much disagreement: trust the original test instead
    if dropped:
        llm.log(f"answer-key check dropped {dropped} doubtful question(s)")
    return kept, dropped
