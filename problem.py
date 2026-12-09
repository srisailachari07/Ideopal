"""problem.py - the problem statement for each project."""
import llm

SYSTEM = ("You are Ideopal, a project mentor for a final-year B.Tech student in India. Write a clear, honest problem statement "
          "for the project. Do not invent numbers, statistics or citations. Use plain, simple English.")
SHAPE = ('{"statement": "problem statement, one paragraph of 110 to 160 words", '
         '"proposed": "proposed solution statement, one paragraph of 90 to 140 words: what the student builds and how it solves the problem", '
         '"objectives": ["3 to 4 short measurable objectives"], "scope": "one or two sentences on what is and is not covered", '
         '"abstract": "project abstract, 170 to 230 words, in two paragraphs", '
         '"limitations": [{"title": "short name of a limit of existing methods", "text": "one sentence"}], '
         '"keywords": ["5 to 6 keywords"]}')


def validate(data):
    statement = " ".join(str(data.get("statement", "")).split())
    objectives = [" ".join(str(o).split()) for o in data.get("objectives", []) if str(o).strip()]
    if len(statement.split()) < 40 or len(objectives) < 2:
        raise ValueError("statement too short or objectives missing")
    return {"statement": statement, "objectives": objectives[:5], "scope": " ".join(str(data.get("scope", "")).split()),
            "proposed": " ".join(str(data.get("proposed", "")).split()), "abstract": " ".join(str(data.get("abstract", "")).split()),
            "limitations": [{"title": " ".join(str(l.get("title", "")).split()), "text": " ".join(str(l.get("text", "")).split())}
                            for l in data.get("limitations", []) if isinstance(l, dict) and str(l.get("text", "")).strip()][:4],
            "keywords": [" ".join(str(k).split()) for k in data.get("keywords", []) if str(k).strip()][:7]}


def simple(idea, domain=""):
    """Always works, with no AI: built from the idea's own problem and outcome text."""
    problem = (idea.get("problem") or "").strip().rstrip(".")
    outcome = (idea.get("outcome") or "").strip().rstrip(".")
    title = idea.get("title", "this project")
    statement = (f"{problem}. " if problem else f"Existing approaches in {domain or 'this area'} leave a gap that this project addresses. ") + \
                (f"This project, {title}, therefore aims to deliver the following: {outcome}." if outcome else
                 f"This project, {title}, therefore designs, builds and tests a solution and verifies it with measured results.")
    how = (idea.get("how_it_works") or idea.get("novelty") or "").strip().rstrip(".")
    proposed = (f"The proposed system, {title}, " + (f"works as follows: {how}. " if how else "is designed, built and tested step by step. ") +
                (f"It is expected to deliver: {outcome}." if outcome else "Its results are verified with measured evidence."))
    abstract = " ".join(x for x in [statement, proposed, "The results are measured and compared with published IEEE work."] if x)
    import basepapers
    kw = list(dict.fromkeys([w.capitalize() for w in basepapers.tokens(idea.get("title", ""))]))[:5] + ([domain] if domain else [])
    return {"statement": statement, "proposed": proposed, "abstract": abstract, "limitations": [], "keywords": kw,
            "objectives": ["Study the existing methods and identify their limits.", f"Design and build: {title}.",
                           "Test the system and record measured results as evidence.",
                           "Compare the results with the base papers and report the improvement."],
            "scope": "", "draft": True}


def write(idea, domain, branch="", plan=None):
    """AI-written problem statement; falls back to simple() when there is no key or the AI fails."""
    if not llm.has_key():
        return simple(idea, domain)
    user = (f"Branch: {branch}\nDomain: {domain}\nProject title: {idea.get('title', '')}\nProblem noted: {idea.get('problem', '')}\n"
            f"Expected outcome: {idea.get('outcome', '')}\nTech: {', '.join(str(t) for t in (idea.get('tech_stack') or []))}\n"
            + (f"Plan summary: {(plan or {}).get('summary', '')}\n" if plan else "") +
            f"Return JSON only in exactly this shape:\n{SHAPE}")
    try:
        return llm.ask_json(SYSTEM, user, validate, max_tokens=1600)
    except Exception:
        return simple(idea, domain)


def as_text(p):
    lines = ["Problem statement", p["statement"], "", "Proposed statement", p.get("proposed", ""), "", "Objectives"] + [f"{i}. {o}" for i, o in enumerate(p["objectives"], 1)]
    if p.get("scope"):
        lines += ["", "Scope", p["scope"]]
    return "\n".join(lines)
