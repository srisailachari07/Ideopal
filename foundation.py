"""
foundation.py - the three Stage 2 jobs:
    1. get_syllabus  - the list of foundation topics for a domain
    2. get_lesson    - a short lesson for one topic
    3. make_test     - 10 multiple-choice questions about that lesson

Each job = instructions (system prompt) + an output shape + a validator + a demo fallback.
Real results are saved in the database, so Claude is called only once per syllabus and lesson.
Demo results (no API key) are NOT saved, so they never get mixed up with real ones.
"""

import json

import categories
import config
import db
import diagrams
import llm
import verify

# =====================================================================
# 1. SYLLABUS
# =====================================================================
SYLLABUS_SYSTEM = """You are Ideopal, a mentor for final-year B.Tech students in India.

Task: write the foundation syllabus for the domain the user gives.

Rules:
- 6 to 10 topics, ordered from basics to advanced.
- Include only what a final-year student needs in order to build a project in this domain.
- Each topic has a title, a one-sentence reason it matters, and 3 to 6 subtopics.
- Use plain, simple English.
- Respond ONLY with valid JSON in the shape given, with no extra text."""

SYLLABUS_SHAPE = """{
  "topics": [
    { "title": "topic title",
      "why_it_matters": "one sentence",
      "subtopics": ["subtopic 1", "subtopic 2", "subtopic 3"] }
  ]
}"""


def validate_syllabus(data):
    topics = data.get("topics")
    if not isinstance(topics, list) or not (3 <= len(topics) <= 12):
        raise ValueError("The syllabus needs between 3 and 12 topics.")
    clean = []
    for i, t in enumerate(topics, start=1):
        if not isinstance(t.get("title"), str) or not t["title"].strip():
            raise ValueError("A topic has no title.")
        subs = t.get("subtopics", [])
        if not isinstance(subs, list):
            raise ValueError("Subtopics must be a list.")
        clean.append({"id": i, "title": t["title"].strip(),
                      "why_it_matters": str(t.get("why_it_matters", "")).strip(),
                      "subtopics": [str(s) for s in subs]})
    return {"topics": clean}


def demo_syllabus(domain):
    names = ["The basics", "Core concepts", "Tools and methods", "Putting it together"]
    return {"topics": [
        {"id": i, "title": f"Demo topic {i}: {n} of {domain}",
         "why_it_matters": "Sample topic shown because no API key is set.",
         "subtopics": ["Sample subtopic A", "Sample subtopic B", "Sample subtopic C"]}
        for i, n in enumerate(names, start=1)]}


SYLLABUS_SYSTEM_MINOR = """You are Ideopal, a mentor for B.Tech students in India.

Task: write the foundation syllabus a SECOND or THIRD YEAR student needs before a small 3 to 5 week mini project in the domain
the user gives.

Rules:
- 4 to 6 topics, ordered from the very basics upwards. Keep it light: only what the mini project needs.
- Each topic has a title, a one-sentence reason it matters, and 3 to 5 subtopics.
- Use plain, simple English. Assume the student knows only first and second year basics.
- Respond ONLY with valid JSON in the shape given, with no extra text."""


def _project_line(project):
    """Tell the AI which project these foundations are for, so they teach what THIS project needs."""
    title = (project or {}).get("title")
    if not title:
        return ""
    about = str((project or {}).get("summary") or (project or {}).get("description") or "")[:400]
    return (f"This student's project: {title}. {about}\nChoose the topics this particular project needs, "
            "so the foundations fit the project and not only the general domain.\n")


def get_syllabus(branch, domain, project=None):
    """Return (syllabus, mode). mode is 'saved', 'live' or 'demo'. A domain key ending in the minor suffix (see
    categories.py) gets the shorter, easier syllabus for a second or third year mini project."""
    saved = db.load_syllabus(domain)
    if saved:
        return saved, "saved"
    minor = categories.is_minor_domain(domain)
    try:
        data = llm.ask_json(
            SYLLABUS_SYSTEM_MINOR if minor else SYLLABUS_SYSTEM,
            f"Branch: {branch}\nDomain: {categories.prompt_domain(domain)}\n{_project_line(project)}\n"
            f"Return JSON in exactly this shape:\n{SYLLABUS_SHAPE}",
            validate_syllabus, max_tokens=2500)
    except llm.NoApiKey:
        return demo_syllabus(categories.clean_domain(domain)), "demo"
    db.save_syllabus(domain, data)
    return data, "live"


# =====================================================================
# 2. LESSON (a full study guide, written in two parts so each request stays small)
# =====================================================================
AUDIENCE = """Your students study in affiliated engineering colleges, and many come from regional-language schools
and have weak basics. Write for them: simple English, short sentences, everyday examples and analogies from
Indian daily life, and explain every technical term the first time you use it. Never skip a step."""

LESSON_A_SYSTEM = """You are Ideopal, a patient teacher for final-year B.Tech students in India.

Task: write the core teaching for ONE topic, so that a student who has never learned it can really understand it.

""" + AUDIENCE + """

Rules:
- overview: what the topic is, why it matters, where it is used in real life, and one simple analogy.
- STAY ON THE TOPIC. Teach exactly the topic and the subtopics you are given, and nothing outside them.
- concepts: 4 to 7 concepts that together cover the topic and ALL of its subtopics, in a sensible learning order.
  Each concept has "covers": the subtopics it teaches, copied EXACTLY as given. Every subtopic you were given must appear in
  the "covers" of at least one concept. Name each concept with the words of the subtopic it teaches.
  For each concept write a full explanation of 3 to 4 short paragraphs separated by blank lines
  (what it is, how it works step by step, why it works that way, one real example), one everyday analogy,
  3 to 5 key points, and the important formula or rule if there is one (explain every symbol; leave it empty if none).
  When a concept is a structure, a process or a sequence of steps, also give a diagram for it, as boxes (nodes) and
  arrows (edges): 3 to 7 boxes with short labels. Otherwise set its diagram to null.
- glossary: 6 to 10 important terms with a one-line meaning each.
- Be accurate. Do not invent numbers, part numbers or specifications. If you are not sure of a detail, leave it out.
- Respond ONLY with valid JSON in the shape given, with no extra text."""

LESSON_A_SHAPE = """{
  "overview": {
    "what_is_it": "simple explanation in 2 to 3 sentences",
    "why_it_matters": "why a student needs it for projects",
    "where_used": ["real-life use 1", "real-life use 2"],
    "analogy": "one everyday analogy"
  },
  "concepts": [
    { "name": "concept name",
      "covers": ["a subtopic copied exactly as given"],
      "explanation": "paragraph 1\\n\\nparagraph 2\\n\\nparagraph 3",
      "analogy": "everyday analogy for this concept",
      "key_points": ["point 1", "point 2", "point 3"],
      "formula": "formula or rule with the meaning of each symbol, or an empty string",
      "diagram": { "title": "diagram title", "kind": "flow", "explain": "what to notice",
                   "nodes": [{"id": "n1", "label": "first box"}, {"id": "n2", "label": "second box"}],
                   "edges": [{"from": "n1", "to": "n2", "label": "what passes"}] } }
  ],
  "glossary": [ {"term": "term", "meaning": "one-line meaning"} ]
}"""

LESSON_B_SYSTEM = """You are Ideopal, a patient teacher for final-year B.Tech students in India.

Task: you are given the core teaching of ONE topic. Now write the learning support that goes with it:
diagrams, worked examples, practice, viva questions and a revision sheet.

""" + AUDIENCE + """

Rules:
- diagrams: 3 to 5 overview diagrams that join the concepts together (the big picture, the full process, how the
  parts relate, a comparison of two approaches). Do not repeat the diagrams already given with each concept. Each diagram is described as boxes
  (nodes) and arrows (edges): 4 to 9 nodes, short labels. kind is one of: flow, blocks, hierarchy, cycle.
  explain says what to notice in the diagram, in 2 to 3 simple sentences.
- worked_examples: 2 or 3 examples. If the topic has numbers, use real numbers and show every calculation step.
  If it has none, walk through a realistic situation step by step. Each ends with the answer.
- common_mistakes: 4 to 6 mistakes or wrong ideas students often have, with the correct idea.
- summary: 8 to 10 short revision bullets covering every concept.
- practice: 5 short questions with the full answer.
- viva: 5 questions an examiner is likely to ask in a viva, each with a short model answer.
- video_searches: 3 plain-English phrases a student could type into YouTube to find a good explanation of THIS topic
  (for example "op-amp inverting amplifier explained step by step"). Each phrase must contain the topic name or one of its
  subtopics. Do not write web addresses.
- standard_diagrams: 2 short phrases to search for the standard textbook pictures of this topic
  (circuit symbols, waveforms and block diagrams that cannot be drawn with boxes and arrows).
- Be accurate. Do not invent numbers, part numbers or specifications. If you are not sure of a detail, leave it out.
- Respond ONLY with valid JSON in the shape given, with no extra text."""

LESSON_B_SHAPE = """{
  "diagrams": [
    { "title": "diagram title", "kind": "flow",
      "explain": "what to notice in this diagram",
      "nodes": [{"id": "n1", "label": "first box"}, {"id": "n2", "label": "second box"}],
      "edges": [{"from": "n1", "to": "n2", "label": "what passes between them"}] }
  ],
  "worked_examples": [
    { "title": "example title", "problem": "the problem", "steps": ["step 1", "step 2"], "answer": "final answer" }
  ],
  "common_mistakes": ["mistake and the correct idea"],
  "summary": ["revision bullet 1", "revision bullet 2"],
  "practice": [ {"question": "question", "answer": "full answer"} ],
  "viva": [ {"question": "viva question", "answer": "short model answer"} ],
  "video_searches": ["phrase 1", "phrase 2", "phrase 3"],
  "standard_diagrams": ["phrase 1", "phrase 2"]
}"""


LESSON_VERSION = 4   # raised when the lesson format gains something new; older saved lessons are written again


def _s(value):
    return str(value or "").strip()


def _strings(value):
    return [_s(x) for x in value if _s(x)] if isinstance(value, list) else []


def _qa(value, need_answer=True):
    out = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, dict) and _s(item.get("question")) and (_s(item.get("answer")) or not need_answer):
            out.append({"question": _s(item["question"]), "answer": _s(item.get("answer"))})
    return out


def _words(text):
    import re
    return {w for w in re.findall(r"[a-z0-9]+", str(text).lower()) if len(w) > 2 and w not in
            {"the", "and", "for", "with", "its", "are", "from", "into", "that", "this", "use", "using"}}


def uncovered_subtopics(subtopics, concepts):
    """Subtopics that no concept teaches. A subtopic counts as covered when a concept lists it (or most of its words) in
    "covers", or when most of its words appear in the concept's name and explanation."""
    missing = []
    for sub in subtopics or []:
        need = _words(sub)
        if not need:
            continue
        ok = False
        for c in concepts:
            listed = set().union(*[_words(x) for x in c.get("covers", [])]) if c.get("covers") else set()
            body = _words(c["name"] + " " + c["explanation"])
            if len(need & listed) / len(need) >= 0.6 or len(need & body) / len(need) >= 0.8:
                ok = True
                break
        if not ok:
            missing.append(sub)
    return missing


def make_validate_lesson_a(topic):
    """validate_lesson_a plus a check that every subtopic of the topic is taught."""
    def check(data):
        lesson = validate_lesson_a(data)
        gone = uncovered_subtopics(topic.get("subtopics", []), lesson["concepts"])
        if gone:
            raise ValueError("these subtopics are not taught yet: " + "; ".join(gone) +
                             ". Add or extend a concept for each, and list it in that concept's covers")
        return lesson
    return check


def validate_lesson_a(data):
    over = data.get("overview")
    if not isinstance(over, dict) or not _s(over.get("what_is_it")):
        raise ValueError("The lesson has no overview.")
    concepts = []
    for c in data.get("concepts") or []:
        if isinstance(c, dict) and _s(c.get("name")) and _s(c.get("explanation")):
            concepts.append({"name": _s(c["name"]), "explanation": _s(c["explanation"]), "covers": _strings(c.get("covers")),
                             "analogy": _s(c.get("analogy")), "key_points": _strings(c.get("key_points")),
                             "formula": _s(c.get("formula")),
                             "diagram": diagrams.clean_diagram(c.get("diagram"))})
    if len(concepts) < 3:
        raise ValueError("The lesson needs at least 3 concepts.")
    glossary = [{"term": _s(g.get("term")), "meaning": _s(g.get("meaning"))}
                for g in data.get("glossary") or [] if isinstance(g, dict) and _s(g.get("term"))]
    return {"overview": {"what_is_it": _s(over["what_is_it"]), "why_it_matters": _s(over.get("why_it_matters")),
                         "where_used": _strings(over.get("where_used")), "analogy": _s(over.get("analogy"))},
            "concepts": concepts, "glossary": glossary}


def validate_lesson_b(data):
    diagram_list = [d for d in (diagrams.clean_diagram(x) for x in data.get("diagrams") or []) if d]
    if not diagram_list:
        raise ValueError("The lesson needs at least one usable diagram.")
    examples = []
    for e in data.get("worked_examples") or []:
        steps = _strings(e.get("steps")) if isinstance(e, dict) else []
        if isinstance(e, dict) and _s(e.get("problem")) and len(steps) >= 2:
            examples.append({"title": _s(e.get("title")) or "Worked example", "problem": _s(e["problem"]),
                             "steps": steps, "answer": _s(e.get("answer"))})
    if not examples:
        raise ValueError("The lesson needs at least one worked example.")
    summary = _strings(data.get("summary"))
    practice = _qa(data.get("practice"))
    if len(summary) < 3 or len(practice) < 2:
        raise ValueError("The lesson needs a summary and practice questions.")
    return {"diagrams": diagram_list, "worked_examples": examples,
            "common_mistakes": _strings(data.get("common_mistakes")), "summary": summary,
            "practice": practice, "viva": _qa(data.get("viva")),
            "video_searches": _strings(data.get("video_searches"))[:4],
            "standard_diagrams": _strings(data.get("standard_diagrams"))[:3]}


def demo_lesson(topic):
    t = topic["title"]
    return {
        "version": LESSON_VERSION, "partial": False,
        "overview": {"what_is_it": f"This is a sample study guide for '{t}'. It appears because no API key is set.",
                     "why_it_matters": "Real guides explain why the topic matters for your project.",
                     "where_used": ["Sample use 1", "Sample use 2"], "analogy": "Sample everyday analogy."},
        "concepts": [{"name": f"Sample concept {i}", "explanation": "Sample explanation.\n\nSecond paragraph.",
                      "analogy": "Sample analogy.", "key_points": ["Sample key point"],
                      "formula": "V = I x R" if i == 1 else "",
                      "diagram": DEMO_QUESTION_DIAGRAM if i == 1 else None} for i in (1, 2, 3)],
        "glossary": [{"term": "Sample term", "meaning": "Sample meaning."}],
        "diagrams": [{"title": "Sample diagram", "kind": "flow", "explain": "Sample: follow the arrows.",
                      "nodes": [{"id": "a", "label": "Input"}, {"id": "b", "label": "Process"},
                                {"id": "c", "label": "Output"}],
                      "edges": [{"from": "a", "to": "b", "label": "data"}, {"from": "b", "to": "c", "label": "result"}]}],
        "worked_examples": [{"title": "Sample example", "problem": "Sample problem.",
                             "steps": ["Sample step 1", "Sample step 2"], "answer": "Sample answer."}],
        "common_mistakes": ["Sample mistake"], "summary": ["Sample revision point 1", "Sample revision point 2",
                                                           "Sample revision point 3"],
        "practice": [{"question": "Sample practice question 1?", "answer": "Sample answer."},
                     {"question": "Sample practice question 2?", "answer": "Sample answer."}],
        "viva": [{"question": "Sample viva question?", "answer": "Sample answer."}],
        "video_searches": [f"{t} explained simply", f"{t} step by step"],
        "standard_diagrams": [f"{t} diagram"],
    }


def get_lesson(branch, domain, topic):
    """Return (lesson, mode). The full guide is written in two parts. Part 1 is saved as soon as it is
    ready, so if part 2 fails only part 2 is written again next time."""
    saved = db.load_lesson(domain, topic["id"])
    if saved and saved.get("version") == LESSON_VERSION and not saved.get("partial"):
        return saved, "saved"
    part_a = saved if (saved and saved.get("version") == LESSON_VERSION) else None
    base = f"Branch: {branch}\nDomain: {categories.prompt_domain(domain)}\nTopic: {topic['title']}\n"
    try:
        if part_a is None:
            user = (base + f"Subtopics to cover: {', '.join(topic.get('subtopics', []))}\n\n"
                    f"Return JSON in exactly this shape:\n{LESSON_A_SHAPE}")
            part_a = dict(llm.ask_json(LESSON_A_SYSTEM, user, make_validate_lesson_a(topic), max_tokens=6000, retries=2),
                          version=LESSON_VERSION, partial=True)
            db.save_lesson(domain, topic["id"], part_a)
        concepts = "\n".join(f"- {c['name']}: {c['explanation'][:350]}" for c in part_a["concepts"])
        user = (base + f"Overview: {part_a['overview']['what_is_it']}\n\nConcepts already taught:\n{concepts}\n\n"
                f"Return JSON in exactly this shape:\n{LESSON_B_SHAPE}")
        part_b = llm.ask_json(LESSON_B_SYSTEM, user, validate_lesson_b, max_tokens=6000)
    except llm.NoApiKey:
        return demo_lesson(topic), "demo"
    lesson = dict(part_a, **part_b, version=LESSON_VERSION, partial=False)
    db.save_lesson(domain, topic["id"], lesson)
    return lesson, "live"


# =====================================================================
# 3. TEST
# =====================================================================
TEST_SYSTEM = """You are Ideopal, a mentor for final-year B.Tech students in India.

Task: write multiple-choice questions that test whether the student understood the lesson given.

Rules:
- Write exactly the number of questions asked.
- Each question has exactly 4 options and exactly ONE correct option.
- Vary which position (A, B, C or D) holds the correct answer.
- Wrong options must be plausible. No trick questions. Never use "all of the above" or "none of the above".
- Test understanding, not memorising. Mix easy and medium questions.
- Give a one or two sentence explanation of why the correct option is right.
- topic_tag is the subtopic the question is about.
- Respond ONLY with valid JSON in the shape given, with no extra text."""

TEST_SHAPE = """{
  "questions": [
    { "question": "question text",
      "options": ["option A", "option B", "option C", "option D"],
      "correct_index": 2,
      "explanation": "why that option is correct",
      "topic_tag": "subtopic name",
      "diagram": null }
  ]
}

For a question with a picture, "diagram" is an object like this instead of null:
{ "title": "short title", "kind": "flow",
  "nodes": [{"id": "n1", "label": "box"}, {"id": "n2", "label": "box"}],
  "edges": [{"from": "n1", "to": "n2", "label": "what passes"}] }"""


def make_validate_test(n):
    def validate(data):
        qs = data.get("questions")
        if not isinstance(qs, list) or len(qs) < n:
            raise ValueError(f"The test needs {n} questions.")
        clean = []
        for q in qs[:n]:
            opts = q.get("options")
            idx = q.get("correct_index")
            if not isinstance(q.get("question"), str) or not q["question"].strip():
                raise ValueError("A question has no text.")
            if not isinstance(opts, list) or len(opts) != 4:
                raise ValueError("Each question needs exactly 4 options.")
            if not isinstance(idx, int) or isinstance(idx, bool) or not (0 <= idx <= 3):
                raise ValueError("A question has no valid correct answer.")
            clean.append({"question": q["question"].strip(), "options": [str(o) for o in opts],
                          "correct_index": idx, "explanation": str(q.get("explanation", "")).strip(),
                          "topic_tag": str(q.get("topic_tag", "")).strip(),
                          "diagram": diagrams.clean_diagram(q.get("diagram"))})   # None when there is no picture
        return clean
    return validate


DEMO_QUESTION_DIAGRAM = {
    "title": "Sample diagram for a question", "kind": "flow", "explain": "",
    "nodes": [{"id": "a", "label": "Input"}, {"id": "b", "label": "Process"}, {"id": "c", "label": "Output"}],
    "edges": [{"from": "a", "to": "b", "label": "data"}, {"from": "b", "to": "c", "label": "result"}]}


def demo_test(n):
    letters = "ABCD"
    questions = []
    for i in range(n):
        correct = i % 4
        questions.append({
            "question": f"Demo question {i + 1}: which option is marked as correct in this demo?",
            "options": [f"Option {letters[k]}" for k in range(4)],
            "correct_index": correct,
            "explanation": f"In this demo the correct answer is Option {letters[correct]}.",
            "topic_tag": "Sample subtopic A" if i % 2 == 0 else "Sample subtopic B",
            "diagram": DEMO_QUESTION_DIAGRAM if i % 5 == 1 else None})
    return questions


DIAGRAM_RULE = """
- For 3 or 4 of the questions, add a "diagram": a small picture the student must read to answer (for example
  "In the diagram, which block does the signal reach after the amplifier?", "What is missing between X and Y?",
  or "What happens if the arrow from A to B is removed?"). Draw it with boxes and arrows (4 to 7 boxes). The question
  must be answerable from the diagram and the lesson, and the question text must refer to the diagram.
  For all other questions set "diagram" to null."""

LESSON_TEST_SYSTEM = TEST_SYSTEM + """
- Spread the questions over ALL the concepts: at least one question for every concept, and use the concept name as topic_tag.
- Mix the kinds: about half check the idea ("which statement is correct", "why does this happen"),
  and the rest apply it (a small calculation, a situation, or what happens if something changes).
  Use the worked examples for the calculation questions.
- Do not copy sentences from the lesson. Ask in new words, so that memorising the text is not enough.""" + DIAGRAM_RULE


def default_question_count(lesson):
    """10 questions, or up to 15 when the lesson has many concepts."""
    concepts = lesson.get("concepts") or []
    return min(15, max(config.TEST_QUESTIONS, 2 * len(concepts))) if concepts else config.TEST_QUESTIONS


def lesson_text(lesson):
    """The lesson as plain text, for the test writer."""
    if "concepts" not in lesson:        # an older, shorter lesson
        return (f"Lesson:\n{lesson['explanation']}\n\nWorked example:\n{lesson.get('worked_example', '')}\n\n"
                "Key points:\n- " + "\n- ".join(lesson["key_points"]))
    parts = []
    for c in lesson["concepts"]:
        parts.append(f"CONCEPT: {c['name']}\n{c['explanation']}\nKey points: " + "; ".join(c["key_points"]) +
                     (f"\nFormula: {c['formula']}" if c["formula"] else ""))
    for e in lesson.get("worked_examples", []):
        parts.append(f"WORKED EXAMPLE: {e['problem']}\nSteps: " + " | ".join(e["steps"]) + f"\nAnswer: {e['answer']}")
    return "\n\n".join(parts)


def make_test(branch, domain, topic, lesson, n=None):
    """Return (questions, mode). A new test is written every time, so retakes have new questions."""
    n = n or default_question_count(lesson)
    user = (f"Branch: {branch}\nDomain: {categories.prompt_domain(domain)}\nTopic: {topic['title']}\n"
            f"Number of questions: {n}\n\n{lesson_text(lesson)}\n\n"
            f"Subtopics: {', '.join(topic.get('subtopics', []))}\n\n"
            f"Return JSON in exactly this shape:\n{TEST_SHAPE}")
    try:
        questions = llm.ask_json(LESSON_TEST_SYSTEM, user, make_validate_test(n), max_tokens=6000)
    except llm.NoApiKey:
        return demo_test(n), "demo"
    questions = filter_blocked(verify.check_questions(questions)[0])
    return questions, "live"


def filter_blocked(questions):
    """Leave out questions that staff have already accepted as faulty."""
    import db
    blocked = db.blocked_hashes()
    kept = [q for q in questions if db.question_hash(q) not in blocked]
    return kept if len(kept) >= max(5, len(questions) - 3) else questions


def track_key(domain, mode):
    """Progress is kept separately for demo and real content, so they never mix."""
    return f"demo:{domain}" if mode == "demo" else domain
