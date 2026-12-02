"""
evidence.py - evidence check-ins: the student proves they built a section.

1. They upload a photo or screenshot of the result and a short note.
2. The AI (if a Google key is set) looks at it against the section's expected output and writes three questions that
   only someone who really built it could answer. If the AI is not available, three standard questions are used.
3. The student answers in their own words. The check-in is complete when there is a picture and three real answers.
The AI never passes or fails the student: the section test still decides that. Staff can read everything.
"""

import config
import llm

ALLOWED = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
MIN_ANSWER_CHARS = 20

SYSTEM = """You are Ideopal. A final-year B.Tech student uploaded a photo or screenshot as evidence that they built one
section of their project. Compare it with what that section should produce.

Respond ONLY with JSON:
{"looks_right": "yes" | "partly" | "unclear",
 "seen": "one sentence: what you can see in the picture",
 "matches": ["what in the picture fits the expected output"],
 "missing": ["what you expected to see but cannot"],
 "questions": ["three short questions about THIS build that only the person who built it could answer"]}

Rules: be honest. If the picture is blurry or unrelated, say "unclear". Never claim to see things that are not there.
Questions must be answerable in two or three sentences, for example why a value was chosen, what happened when
they changed something, or what went wrong first."""


def image_kind(raw):
    """The real file type from its first bytes (not from its name), or None if it is not a PNG, JPEG or WEBP picture."""
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return None


def check_upload(raw):
    """Returns (mime, error). error is None when the file is fine."""
    if not raw:
        return None, "The file is empty."
    if len(raw) > config.MAX_EVIDENCE_BYTES:
        return None, f"The picture is larger than {config.MAX_EVIDENCE_BYTES // (1024 * 1024)} MB. Take a smaller photo."
    kind = image_kind(raw)
    if not kind:
        return None, "Please upload a PNG, JPG or WEBP picture."
    try:                                            # the picture must really open, not just start like one
        import io
        from PIL import Image
        Image.open(io.BytesIO(raw)).verify()
    except ImportError:
        pass
    except Exception:
        return None, "That picture could not be opened. Take it again or save it as PNG or JPG."
    return kind, None


def _list(value, limit=6):
    return [" ".join(str(x).split()) for x in (value or []) if str(x).strip()][:limit]


def validate_review(data):
    questions = _list(data.get("questions"), 3)
    if len(questions) < 3:
        raise ValueError("Three questions are needed.")
    looks = str(data.get("looks_right", "unclear")).lower()
    return {"looks_right": looks if looks in ("yes", "partly", "unclear") else "unclear",
            "seen": " ".join(str(data.get("seen", "")).split())[:300],
            "matches": _list(data.get("matches")), "missing": _list(data.get("missing")), "questions": questions}


def standard_questions(section, guide):
    first = (guide.get("steps") or [{}])[0].get("do", "the first step")
    expected = (guide.get("check_output") or ["the expected result"])[0]
    return [f"In your own words, what did you do in this section ({section['title']}) and why?",
            f"What was the hardest part (for example around: {first}) and how did you solve it?",
            f"How do you know your result matches this expected output: {expected}?"]


def review(section, guide, image, note):
    """Returns (review dict, ai_used). image = (mime, bytes). Never raises: falls back to standard questions."""
    expected = "; ".join(guide.get("check_output") or []) or "the section's result"
    user = (f"Section {section['id']}: {section['title']}\nGoal: {section.get('goal', '')}\n"
            f"Expected output: {expected}\nStudent's note: {note or '(none)'}")
    try:
        return llm.ask_vision_json(SYSTEM, user, [image], validate_review), True
    except Exception as error:                       # no key, no picture support, quota, bad reply: carry on
        llm.log(f"evidence review skipped: {str(error)[:150]}")
        return {"looks_right": "unclear", "seen": "", "matches": [], "missing": [],
                "questions": standard_questions(section, guide)}, False


def is_complete(has_image, answers):
    good = [a for a in answers if len(" ".join(str(a).split())) >= MIN_ANSWER_CHARS]
    return bool(has_image) and len(good) >= 3
