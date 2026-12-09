"""
agent.py - the "brain" of Ideopal (Stage 1: project ideas).

An AI agent, in its simplest form, is:
    1. INSTRUCTIONS  (the system prompt: who the agent is and how it behaves)
    2. A MODEL       (Claude, called through the API)
    3. A STRUCTURED OUTPUT (so our app can read the answer reliably)

This file contains those three things for Stage 1.
"""

import json
import os

import config  # loads the key file if there is one
import llm
import budgets
import categories
import websearch

# ---------------------------------------------------------------------------
# 1. INSTRUCTIONS - the system prompt.
#    This is the most important part. It tells the model its role and rules.
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You are Ideopal, a mentor for B.Tech students in India.

Your job in this step: suggest NEW, achievable project ideas for the branch and domain the student chose.
The project category (Major or Minor) is given in the request. Follow its rules for size, time and difficulty.

Rules:
- Avoid overused ideas (basic attendance system, simple chatbot, e-commerce site, etc.).
- Every idea must be realistic to finish in the time given for its category.
- Every idea must solve a real problem, ideally one relevant to India.
- Be specific: name real components, tools, algorithms or methods.
- Match the student's skill level and budget when given.
- For every idea also say what the student will need: the parts or hardware with an approximate price in rupees,
  the software (free if possible), and the skills. Keep prices approximate and never invent exact part numbers.
- Respond ONLY with valid JSON, no extra text.
"""

# The exact shape we want back. Our app code depends on these field names.
JSON_SHAPE = """{
  "ideas": [
    {
      "title": "short project title",
      "problem": "the real problem it solves (1-2 sentences)",
      "novelty": "what is new compared with common existing projects (1-2 sentences)",
      "key_components": ["component or tool 1", "component or tool 2"],
      "difficulty": "Easy | Medium | Hard",
      "estimated_cost_inr": "e.g. 3000-6000 (use 'Software only' if no hardware)",
      "outcome": "what the finished project will do (1 sentence)",
      "materials_needed": ["part or hardware (about Rs. 500)", "another part (about Rs. 200)"],
      "software_needed": ["tool name (free)"],
      "skills_needed": ["a skill the student should have or learn"],
      "duration_weeks": "e.g. 10-14",
      "inspired_by": "name of the source from the research notes, or 'original idea'"
    }
  ]
}"""


def style_line(style):
    note = budgets.STYLE_NOTES.get(style, "")
    return f"Idea style: {note}" if note else ""


def build_user_message(branch, domain, skills, budget, num_ideas, notes="", avoid=None, style="", category="major", year="", topic=""):
    """Turn the student's choices into the message we send to the model."""
    research_part = ""
    if notes:
        research_part = (
            "Recent web research (use it to make the ideas current, and make sure none of "
            "your ideas is a copy of what is listed here):\n" + notes + "\n\n")
    avoid_part = ""
    if avoid:
        avoid_part = "Do not repeat or closely copy these titles that were already suggested:\n- " + "\n- ".join(avoid) + "\n\n"
    topic_part = ""
    if topic:
        topic_part = (f"The student searched for projects about: {topic}\n"
                      f"Every idea must be clearly about this topic, inside the domain below. Do not drift to other topics.\n\n")
    return research_part + avoid_part + topic_part + (
        f"{categories.idea_rules(category, year)}\n\n"
        f"Branch: {branch}\n"
        f"Domain: {domain}\n"
        f"Student skills: {skills or 'not specified'}\n"
        f"Budget: {budget or 'not specified'} (the total cost of every idea must stay inside this)\n"
        f"{style_line(style)}\n"
        f"Suggest {num_ideas} different project ideas.\n"
        f"Return JSON in exactly this shape:\n{JSON_SHAPE}"
    )


# ---------------------------------------------------------------------------
# 2. THE MODEL CALL - talk to Gemini or Claude (llm.py picks the one you set up).
# ---------------------------------------------------------------------------
BATCH = 5   # ideas asked for in one request; bigger requests are split so they do not time out


DIFFICULTY_ORDER = {"Hard": 0, "Medium": 1, "Easy": 2}


def normalise_difficulty(text):
    t = str(text or "").lower()
    for word in ("hard", "medium", "easy"):
        if word in t:
            return word.capitalize()
    return "Medium"


def tag_ideas(ideas, category="major", year=""):
    """Put the project category on every idea (it is saved with the chosen idea) and keep the duration in range."""
    for idea in ideas:
        idea["category"] = category
        idea["study_year"] = year if category == "minor" else ""
        idea["duration_weeks"] = categories.fix_duration(idea.get("duration_weeks"), category)
    return ideas


def sort_hardest_first(ideas):
    """Stable: hardest ideas first, same order inside each level."""
    return sorted(ideas, key=lambda i: DIFFICULTY_ORDER.get(i.get("difficulty"), 1))


def validate_ideas(data):
    """Check the reply and fill any missing field, so the screen never breaks."""
    ideas = data.get("ideas")
    if not isinstance(ideas, list) or not ideas:
        raise ValueError("The reply had no ideas.")
    lists = ("key_components", "materials_needed", "software_needed", "skills_needed")
    clean = []
    for idea in ideas:
        if not isinstance(idea, dict) or not str(idea.get("title", "")).strip():
            continue
        item = {k: str(idea.get(k, "")).strip() for k in
                ("title", "problem", "novelty", "difficulty", "estimated_cost_inr", "outcome",
                 "duration_weeks", "inspired_by")}
        for k in lists:
            value = idea.get(k)
            item[k] = [str(x).strip() for x in value if str(x).strip()] if isinstance(value, list) else []
        item["difficulty"] = normalise_difficulty(item["difficulty"])
        clean.append(item)
    if not clean:
        raise ValueError("The reply had no usable ideas.")
    return clean


def generate_ideas(branch, domain, skills="", budget="", num_ideas=5,
                   model=None, use_web=False, info=None, avoid_titles=None, progress=None, style="", status=None,
                   category="major", year="", topic=""):
    """Return (ideas, mode). Falls back to demo data without an API key.

    use_web=True first searches the web and uses what it finds. Tries Google Search first, then
    arXiv and GitHub. If you pass a dict as info, it gets 'sources' (web pages found),
    'web_used' ('google', 'arxiv/github' or 'none') and 'web_error' (why a search did not work).
    avoid_titles: titles not to repeat (used by "suggest more ideas").
    progress(done, wanted): called after each batch. status(text): called when a new step starts."""
    say = status or (lambda text: None)
    if info is None:
        info = {}
    info.update(sources=[], web_used="none", web_error="")
    if not llm.has_key():
        return tag_ideas(demo_ideas(branch, domain), category, year), "demo"

    notes = ""
    if use_web:
        reasons = []
        say("Searching the web for recent projects")
        notes, sources = llm.research(
            f"Find recent (last 2 years) " + ("final-year major" if category == "major" else "small mini") +
            f" engineering projects, research papers and student innovations in {domain} ({branch})"
            + (f", about {topic}" if topic else "") + ". "
            f"List what each one did.", error_out=reasons)
        if notes:
            info.update(sources=sources, web_used="google")
        else:
            say("Trying research papers and GitHub instead")
            notes, sources, errors = websearch.search(f"{domain} {topic}".strip())
            if notes:
                info.update(sources=sources, web_used="arxiv/github")
            reasons.extend(errors)
            if not notes and not errors:
                reasons.append("nothing was found for this domain")
        info["web_error"] = "; ".join(r for r in reasons if r)

    titles = list(avoid_titles or [])
    seen = {t.casefold() for t in titles}
    collected = []
    for call in range(-(-num_ideas // BATCH)):
        want = min(BATCH, num_ideas - len(collected))
        if want <= 0:
            break
        say(f"Writing ideas {len(collected) + 1} to {len(collected) + want}")
        llm.log(f"idea batch {call + 1}: asking for {want} ideas")
        try:
            batch = llm.ask_json(
                SYSTEM_PROMPT, build_user_message(branch, domain, skills, budget, want, notes, titles, style, category, year, topic),
                validate_ideas, max_tokens=min(8000, 700 * want + 800))
        except Exception:
            if collected:          # keep the ideas we already have rather than lose everything
                break
            raise
        for idea in batch:
            if idea["title"].casefold() not in seen:
                seen.add(idea["title"].casefold())
                titles.append(idea["title"])
                collected.append(idea)
        if progress:
            progress(min(len(collected), num_ideas), num_ideas)
    return tag_ideas(sort_hardest_first(collected[:num_ideas]), category, year), "live"


def idea_from_title(branch, domain, title, skills="", budget="", category="major", year=""):
    """Build ONE full idea card for a title the student already has (for example one copied from an earlier list).
    The title is kept exactly as given. Returns (idea, mode)."""
    title = " ".join(str(title).split())
    if not llm.has_key():
        idea = {"title": title, "problem": f"Draft for the project \"{title}\". Add an API key to get the full details.",
                "novelty": "Not written yet.", "key_components": [], "difficulty": "Hard",
                "estimated_cost_inr": "", "outcome": f"A working result for: {title}", "materials_needed": [],
                "software_needed": [], "skills_needed": [], "duration_weeks": ""}
        return tag_ideas([idea], category, year)[0], "demo"
    message = (f"{categories.idea_rules(category, year)}\n\nBranch: {branch}\nDomain: {domain}\n"
               f"Student skills: {skills or 'not specified'}\nBudget: {budget or 'not specified'}\n"
               f"Write exactly ONE project idea for this project title, and keep the title word for word: {title}\n"
               f"Return JSON in exactly this shape:\n{JSON_SHAPE}")
    batch = llm.ask_json(SYSTEM_PROMPT, message, validate_ideas, max_tokens=1500)
    idea = batch[0]
    idea["title"] = title
    return tag_ideas([idea], category, year)[0], "live"


# ---------------------------------------------------------------------------
# 3. STRUCTURED OUTPUT - turn the model's text into Python data safely.
# ---------------------------------------------------------------------------
def parse_ideas(text):
    """Extract the JSON from the model's reply. Models sometimes wrap JSON in ``` fences."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    start, end = text.find("{"), text.rfind("}")
    data = json.loads(text[start:end + 1])
    return data["ideas"]


def demo_ideas(branch, domain):
    """Sample ideas so you can run the app before you have an API key."""
    return [
        {
            "title": f"Demo idea 1 for {domain}",
            "problem": "This is sample data shown because no API key is set.",
            "novelty": "Add a Google or Claude API key to get real, fresh ideas.",
            "key_components": ["Component A", "Component B"],
            "difficulty": "Hard",
            "estimated_cost_inr": "3000-5000",
            "outcome": f"A working prototype in {branch} / {domain}.",
            "materials_needed": ["Sample part A (about Rs. 300)", "Sample part B (about Rs. 200)"],
            "software_needed": ["Sample software (free)"],
            "skills_needed": ["Basic programming"],
            "duration_weeks": "8-12",
        },
        {
            "title": f"Demo idea 2 for {domain}",
            "problem": "Second sample idea, so you can test the selection screen.",
            "novelty": "Real ideas will be specific to your branch and domain.",
            "key_components": ["Tool X", "Tool Y"],
            "difficulty": "Easy",
            "estimated_cost_inr": "Software only",
            "outcome": "A tested software prototype.",
            "materials_needed": [],
            "software_needed": ["Python (free)"],
            "skills_needed": ["Python basics"],
            "duration_weeks": "6-8",
        },
    ]
