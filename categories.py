"""
categories.py - Major and Minor projects.

Major project: final year, second semester (4-2). New, innovative work that runs for 12 to 16 weeks.
Minor project: second or third year. Small and focused, 3 to 5 weeks.

The category is saved inside the chosen idea (idea["category"], idea["study_year"]), so it follows the student through the
plan, the foundations, the build, the report and the review slides. Ideas and plans saved before this existed are Major.
"""

MAJOR, MINOR = "major", "minor"

INFO = {
    MAJOR: {"label": "Major project", "when": "Final year, second semester (4-2)", "weeks": (12, 16), "team": "2 to 4",
            "sections": "6 to 8", "foundation_topics": "6 to 10", "short": "12 to 16 weeks",
            "report": "an IEEE paper and a project book of about 50 to 60 pages", "reviews": 3},
    MINOR: {"label": "Minor project", "when": "Second or third year", "weeks": (3, 5), "team": "1 to 3",
            "sections": "4 to 5", "foundation_topics": "4 to 6", "short": "3 to 5 weeks",
            "report": "a short IEEE-style paper and a project report of about 30 to 35 pages", "reviews": 2},
}
YEARS = ["2nd year", "3rd year"]
CHOICES = {
    MAJOR: "Major project: final year (4-2)",
    MINOR: "Minor project: 2nd or 3rd year",
}
MINOR_SUFFIX = " - basics (2nd/3rd year)"


def of(idea):
    """The category of an idea. Anything saved before categories existed is a Major project."""
    return MINOR if (idea or {}).get("category") == MINOR else MAJOR


def label(idea_or_category):
    key = idea_or_category if isinstance(idea_or_category, str) else of(idea_or_category)
    return INFO[key]["label"]


def info(idea_or_category):
    key = idea_or_category if isinstance(idea_or_category, str) else of(idea_or_category)
    return INFO[key]


def tag_line(idea):
    """For headings: 'Major project' or 'Minor project (2nd year)'."""
    cat = of(idea)
    year = f" ({idea['study_year']})" if cat == MINOR and idea.get("study_year") else ""
    return f"{INFO[cat]['label']}{year}"


PROJECT_MARK = " ~"


def project_tag(idea):
    """A short fixed code for one project idea, so every project has its own foundations."""
    import hashlib
    title = str((idea or {}).get("title") or "").strip().lower()
    return hashlib.sha1(title.encode()).hexdigest()[:8] if title else ""


def foundation_domain(domain, idea):
    """The key under which a student's foundation syllabus, lessons and test progress are kept. Every project idea has its
    own foundations, and a Minor project has shorter, easier ones, so the key holds the domain, the minor mark if any, and a
    code for the project."""
    if not domain:
        return domain
    key = domain + MINOR_SUFFIX if of(idea) == MINOR else domain
    tag = project_tag(idea)
    return key + PROJECT_MARK + tag if tag else key


def is_minor_domain(domain):
    return MINOR_SUFFIX in str(domain)


def prompt_domain(domain):
    """The domain as the AI should read it: the key without the project code."""
    d = str(domain)
    return d.rsplit(PROJECT_MARK, 1)[0] if PROJECT_MARK in d else d


def clean_domain(domain):
    return prompt_domain(domain).replace(MINOR_SUFFIX, "")


def idea_rules(category, year=""):
    """Rules about the kind of ideas to suggest, added to the idea request."""
    if category == MINOR:
        who = f"a {year} B.Tech student" if year else "a second or third year B.Tech student"
        easy = "mostly Easy" if year == "2nd year" else "about half Easy and 4 in 10 Medium"
        return (f"PROJECT CATEGORY: MINOR PROJECT for {who}. It must be finished in 3 to 5 weeks by a team of 1 to 3 students.\n"
                "- Keep each idea small and focused: ONE clear working demo, a few parts or one small program, easy to find "
                "parts, and only skills the student has or can learn in about a week.\n"
                f"- Difficulty: {easy}, and at most 1 idea in 10 Hard. Use only the words Easy, Medium or Hard.\n"
                "- duration_weeks must be between 3 and 5. Keep the cost low.\n"
                "- Research-level novelty is not needed, but do not suggest the most overused projects. Give each a small, "
                "useful twist.")
    return ("PROJECT CATEGORY: MAJOR PROJECT for the final year, second semester (4-2). It runs for 12 to 16 weeks for a team "
            "of 2 to 4 students.\n"
            "- Every idea must be new and innovative: use current methods and technologies, solve a real problem, and have a "
            "clear novelty and a measurable result, with enough depth for an IEEE-style paper.\n"
            "- Difficulty: about 3 in 5 ideas must be Hard (real engineering), a few Medium, at most 1 in 10 Easy. Use only the "
            "words Easy, Medium or Hard. Hard must still be finishable in 12 to 16 weeks.\n"
            "- duration_weeks must be between 12 and 16.")


def plan_rules(category, year=""):
    """Rules about the size of the project plan."""
    if category == MINOR:
        return ("PROJECT CATEGORY: MINOR PROJECT (second or third year), 3 to 5 weeks, a team of 1 to 3. Keep it small: "
                "4 to 5 build sections, each doable in a few days; total_time must be 3 to 5 weeks; 3 to 8 simple, cheap "
                "materials; common, easy tools. One clear working result.")
    return ("PROJECT CATEGORY: MAJOR PROJECT (final year, 4-2), 12 to 16 weeks, a team of 2 to 4. It should show real "
            "innovation and depth: 6 to 8 build sections; total_time must be 12 to 16 weeks; include testing and "
            "evaluation of results, and upgrade ideas that go beyond the basics.")


def fix_duration(text, category):
    """Keep the stated duration inside the category's range."""
    import re
    lo, hi = INFO[category]["weeks"]
    nums = [int(n) for n in re.findall(r"\d+", str(text))][:2]
    if nums and lo <= min(nums) and max(nums) <= hi:
        return str(nums[0]) if len(nums) == 1 or nums[0] == nums[1] else f"{nums[0]}-{nums[1]}"   # digits only: the app adds "weeks"
    return f"{lo}-{hi}"
