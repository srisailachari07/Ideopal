"""
selftest.py - checks Ideopal's AI output for you, so you do not have to click through every project by hand.

It uses your real Google key to make ideas, a plan, and build guides for several kinds of projects (Major and Minor,
software and hardware), then checks them: difficulty mix, durations, section counts, prices, complete code, working Python
syntax, wiring tables and so on. It prints a report, saves it as selftest_report.txt, and keeps everything the AI wrote in the folder selftest_output.

Run (in the project folder):
    python selftest.py                 3 scenarios, about 12 to 15 AI calls
    python selftest.py --all           all 6 scenarios, about 25 to 30 AI calls
    python selftest.py --only 2,4      only scenarios 2 and 4
    python selftest.py --pause 8       wait 8 seconds between calls (use more if you see quota errors)

It uses a temporary database, so your accounts and progress are not touched.
"""
import argparse
import ast
import os
import re
import sys
import tempfile
import time

_tmp = tempfile.mkdtemp()
os.environ["PMAI_DB"] = os.path.join(_tmp, "selftest.db")      # must be set before the app modules are imported

import agent        # noqa: E402
import budgets      # noqa: E402
import buildguide   # noqa: E402
import categories   # noqa: E402
import db           # noqa: E402
import llm          # noqa: E402
import parts        # noqa: E402

SCENARIOS = [
    (1, "ECE", "Embedded Systems", "major", ""),
    (2, "CSE / IT", "Machine Learning", "major", ""),
    (3, "ECE", "Internet of Things (IoT)", "minor", "2nd year"),
    (4, "CSE / IT", "Generative AI and LLM Applications", "minor", "3rd year"),
    (5, "Mechanical", "Robotics and Mechatronics", "major", ""),
    (6, "Civil", "Smart and Sustainable Cities", "minor", "3rd year"),
]
N_IDEAS = 5


class Report:
    def __init__(self):
        self.lines, self.counts = [], {"PASS": 0, "WARN": 0, "FAIL": 0}

    def add(self, status, text):
        self.counts[status] += 1
        self.lines.append(f"  [{status}] {text}")
        print(self.lines[-1], flush=True)

    def head(self, text):
        self.lines.append(text)
        print(text, flush=True)

    def check(self, ok, good, bad, severity="FAIL"):
        self.add("PASS" if ok else severity, good if ok else bad)
        return ok


def weeks_in(text):
    """The week numbers in '12 to 16 weeks for a team of 3' (only the numbers that belong to 'weeks')."""
    m = re.search(r"(\d+)\s*(?:to|-|–)?\s*(\d+)?\s*weeks?", str(text), re.I)
    if m:
        return [int(x) for x in m.groups() if x]
    return [int(n) for n in re.findall(r"\d+", str(text))][:2]


BUSY_WORDS = ("taking too long", "did not answer", "503", "429", "quota", "busy")


def timed(rep, label, fn, pause, retry_wait=45):
    """Run one AI step. If Google was only busy, wait and try once more before calling it a failure."""
    start = time.time()
    for attempt in (1, 2):
        try:
            out = fn()
            rep.add("PASS", f"{label} ({time.time() - start:.0f} s)")
            time.sleep(pause)
            return out
        except Exception as error:
            text = str(error)
            if attempt == 1 and any(w in text.lower() for w in BUSY_WORDS):
                print(f"  ... Google was busy, waiting {retry_wait} s and trying {label} once more", flush=True)
                time.sleep(retry_wait)
                continue
            rep.add("FAIL", f"{label} failed after {time.time() - start:.0f} s: {text[:220]}")
            time.sleep(pause)
            return None


def check_ideas(rep, ideas, category):
    lo, hi = categories.INFO[category]["weeks"]
    rep.check(len(ideas) >= N_IDEAS - 1, f"{len(ideas)} ideas returned", f"only {len(ideas)} of {N_IDEAS} ideas returned")
    rep.check(len({i["title"].casefold() for i in ideas}) == len(ideas), "titles are all different", "duplicate titles")
    rep.check(all(lo <= min(weeks_in(i["duration_weeks"]) or [0]) and max(weeks_in(i["duration_weeks"]) or [99]) <= hi
                  for i in ideas), f"every duration is inside {lo} to {hi} weeks",
              "some durations are outside the range: " + ", ".join(i["duration_weeks"] for i in ideas))
    levels = [i["difficulty"] for i in ideas]
    hard = levels.count("Hard") / len(levels)
    if category == "major":
        rep.check(hard >= 0.4, f"{hard:.0%} of the ideas are Hard (target about 60%)",
                  f"only {hard:.0%} Hard, a major project list should be mostly Hard ({levels})", "WARN")
    else:
        easy_med = (levels.count("Easy") + levels.count("Medium")) / len(levels)
        rep.check(easy_med >= 0.6, f"{easy_med:.0%} are Easy or Medium", f"only {easy_med:.0%} Easy or Medium ({levels})", "WARN")
    rep.check(all(i.get("problem") and i.get("novelty") and i.get("outcome") for i in ideas), "every idea has a problem, novelty and outcome",
              "some ideas are missing text")
    short = [i["title"] for i in ideas if len(i["problem"]) < 25]
    rep.check(not short, "problems are described properly", f"very short problem text in: {short}", "WARN")


def check_plan(rep, plan, idea, category, domain):
    n = len(plan["sections"])
    want = (6, 8) if category == "major" else (4, 5)
    rep.check(want[0] <= n <= want[1], f"{n} build sections (target {want[0]} to {want[1]})",
              f"{n} build sections, target is {want[0]} to {want[1]}", "WARN")
    lo, hi = categories.INFO[category]["weeks"]
    nums = weeks_in(plan["total_time"])
    rep.check(bool(nums) and lo <= min(nums) and max(nums) <= hi + 2, f"total time '{plan['total_time']}' fits {lo} to {hi} weeks",
              f"total time '{plan['total_time']}' does not fit {lo} to {hi} weeks", "WARN")
    rep.check(plan["project_type"] in ("software", "hardware", "mixed"), f"project type: {plan['project_type']}", "no project type")
    hw_domain = budgets.kind_of(idea.get("_branch", ""), domain) != "software"
    if plan["project_type"] != "hardware":
        rep.check(len(plan["file_structure"]) >= 2, f"{len(plan['file_structure'])} files planned", "no file structure for a project with code")
    rep.check(len(plan["tech_stack"]) >= 1, "tech stack is listed", "no tech stack", "WARN")
    rows = parts.parts_list(plan)
    priced = [r for r in rows if not r["free"] and r["unit_high"] > 0]
    rep.check(all(r["free"] or r["unit_high"] > 0 for r in rows), f"all {len(rows)} materials have a readable price",
              "some materials have no readable price: " + ", ".join(r["item"] for r in rows if not r["free"] and not r["unit_high"]), "WARN")
    expensive = [r["item"] for r in priced if r["unit_high"] > 20000]
    rep.check(not expensive, "no single part looks absurdly priced", f"very high prices for: {expensive}", "WARN")
    warn = parts.check_budget(parts.totals(rows), idea)
    rep.check(warn is None, f"parts total {parts.money_range(**parts.totals(rows))} is near the idea's estimate",
              "parts total is well above the idea's own estimate: " + str(warn)[:120], "WARN")


def check_section(rep, guide, section, plan):
    rep.check(len(guide["steps"]) >= 5, f"{len(guide['steps'])} steps", f"only {len(guide['steps'])} steps", "WARN")
    rep.check(all(s["details"] and s["expect"] for s in guide["steps"]), "every step has details and an expected result",
              "some steps lack details or an expected result", "WARN")
    kind = plan["project_type"]
    files = guide.get("files", [])
    if kind in ("software", "mixed") or files:
        if kind == "software":           # a software project's first section must give code; later ones may be a test or a report
            rep.check(bool(files), f"{len(files)} code file(s) given", "no code files in a software section",
                      "FAIL" if section["id"] == 1 else "WARN")
        elif files:
            rep.add("PASS", f"{len(files)} code file(s) given")
        else:
            rep.add("PASS", "no code in this section (assembly or testing), which is fine for a hardware or mixed project")
        for f in files:
            lines = len(f["code"].splitlines())
            small_ok = f["filename"].lower().endswith((".txt", ".md", ".json", ".yaml", ".yml", ".cfg", ".ini", ".toml", ".gitignore", ".env.example"))
            rep.check(lines >= 8 or small_ok, f"{f['filename']}: {lines} lines", f"{f['filename']} is only {lines} lines, probably too thin", "WARN")
            if f["language"] in ("python", "py"):
                try:
                    ast.parse(f["code"])
                    rep.add("PASS", f"{f['filename']}: valid Python syntax")
                except SyntaxError as e:
                    rep.add("FAIL", f"{f['filename']}: Python syntax error line {e.lineno}: {e.msg}")
        known = {x["path"] for x in plan.get("file_structure", [])}
        if known:
            stray = [f["filename"] for f in files if f["filename"] not in known]
            rep.check(not stray, "file names match the planned file structure", f"files not in the plan's file structure: {stray}", "WARN")
        run = guide.get("run") or {}
        rep.check(bool(run.get("command")) and bool(run.get("expected_output")), "run command and expected output given",
                  "missing the run command or the expected output", "WARN")
    firmware = any(f["language"] in ("c", "cpp", "c++", "arduino", "ino") or f["filename"].lower().endswith((".ino", ".cpp", ".h"))
                   for f in files)
    if kind in ("hardware", "mixed") and (firmware or kind == "hardware"):
        rep.check(len(guide.get("connections", [])) >= 2, f"{len(guide.get('connections', []))} connections listed",
                  "a firmware or hardware section without a wiring table", "WARN")
        rep.check(bool(guide.get("before_power_on")), "before-power-on checks given", "no power-on checks", "WARN")
        rep.check(bool(guide.get("measurements")), f"{len(guide.get('measurements', []))} measurements given", "no measurements", "WARN")


def save_output(n, name, data):
    """Keep what the AI wrote in selftest_output/, so the actual ideas, plans and code can be read afterwards."""
    import json
    folder = os.path.join(os.getcwd(), "selftest_output")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f"scenario{n}_{name}.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)


def run_scenario(n, branch, domain, category, year, pause, sections_to_check):
    rep = Report()
    rep.head(f"\n=== Scenario {n}: {categories.INFO[category]['label']} | {branch} | {domain}" + (f" | {year}" if year else ""))
    kind, choices, default = budgets.budget_options(branch, domain, category)
    ideas = timed(rep, f"ideas ({N_IDEAS})", lambda: agent.generate_ideas(branch, domain, "", choices[default], N_IDEAS,
                                                                          use_web=False, category=category, year=year)[0], pause)
    if not ideas:
        return rep
    save_output(n, "ideas", ideas)
    check_ideas(rep, ideas, category)
    pick = next((i for i in ideas if (i["difficulty"] == "Hard") == (category == "major")), ideas[0])
    pick["_branch"] = branch
    rep.head(f"  chosen idea: {pick['title']} ({pick['difficulty']}, {pick['duration_weeks']} weeks)")
    student = dict(db.get_or_create_student("Self Test", f"SELFTEST{n}"), branch=branch, domain=domain)
    got = timed(rep, "project plan", lambda: buildguide.get_plan(student, pick), pause)
    if not got:
        return rep
    plan = got[0]
    save_output(n, "idea", pick)
    save_output(n, "plan", plan)
    check_plan(rep, plan, pick, category, domain)
    sections = plan["sections"]
    chosen = [sections[0]] + ([sections[-1]] if sections_to_check > 1 and len(sections) > 1 else [])
    for s in chosen:
        rep.head(f"  section {s['id']}: {s['title']}")
        guide = timed(rep, f"guide for section {s['id']}", lambda s=s: buildguide.get_section(student, pick, plan, s, None, "live")[0], pause)
        if guide:
            save_output(n, f"section_{s['id']}", guide)
            check_section(rep, guide, s, plan)
    return rep


def main():
    ap = argparse.ArgumentParser(description="Checks Ideopal's AI output with your real Google key.")
    ap.add_argument("--all", action="store_true", help="run all 6 scenarios")
    ap.add_argument("--only", default="", help="comma separated scenario numbers, for example 2,4")
    ap.add_argument("--pause", type=float, default=5, help="seconds to wait between AI calls")
    ap.add_argument("--sections", type=int, default=2, help="how many sections to write per project (1 or 2)")
    ap.add_argument("--stand-in", action="store_true", help="use the built-in fake model (tests this script, not the AI)")
    args = ap.parse_args()
    if args.stand_in:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests"))
        import fake_model
        llm.has_key = lambda: True
        llm.ask_json = fake_model.ask_json
        args.pause = 0
    elif not llm.has_key():
        raise SystemExit("No Google key found. Put it in gemini_key.txt first. (Use --stand-in to test this script without a key.)")
    db.init_db()
    wanted = {int(x) for x in args.only.split(",") if x.strip()} or ({s[0] for s in SCENARIOS} if args.all else {1, 2, 3})
    reports = [run_scenario(*s[0:5], args.pause, args.sections) for s in SCENARIOS if s[0] in wanted]
    total = {k: sum(r.counts[k] for r in reports) for k in ("PASS", "WARN", "FAIL")}
    summary = (f"\nSUMMARY: {total['PASS']} passed, {total['WARN']} warnings, {total['FAIL']} failures "
               f"({'stand-in model' if args.stand_in else 'real Google model'})")
    print(summary)
    with open("selftest_report.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(line for r in reports for line in r.lines) + "\n" + summary + "\n")
    print("Report saved as selftest_report.txt. WARN means 'look at this'; FAIL means the app or the AI output is broken.")
    raise SystemExit(1 if total["FAIL"] else 0)


if __name__ == "__main__":
    main()
