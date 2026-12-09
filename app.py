"""
app.py - the web pages of Ideopal (Stage 1 + Stage 2).

Run with:   streamlit run app.py

Streamlit re-runs this whole file from top to bottom every time the user clicks something.
To remember things between clicks we use st.session_state (called S below).

The student moves through these "views":
    ideas   -> choose branch, domain and a project idea        (Stage 1)
    topics  -> the list of foundation topics, locked or open   (Stage 2)
    lesson  -> read the lesson for one topic
    test    -> answer the multiple-choice test
    result  -> see the score; pass unlocks the next topic
    plan    -> the project plan: titles, materials, block diagram, expected output (Stage 3)
    section -> the step-by-step build guide for one section
    stest / sresult -> the test after a build section
"""

import html
import os
import json
import time
import uuid
from pathlib import Path

import streamlit as st

import agent
import auth
import budgets
import categories
import buildguide
import config
import db
import diagrams
import figures
import evidence
import examguard
import foundation
import ideapdf
import grading
import llm
import parts
import prep
import progress
import projectcode
import ui
import docexport
import reports

st.set_page_config(page_title="Ideopal", page_icon=str(Path(__file__).with_name("assets") / "favicon.png"),
                   layout="wide")
db.init_db()

BRANCHES = json.loads(Path(__file__).with_name("branches.json").read_text())
S = st.session_state
for key, default in [("student", None), ("view", "ideas"), ("ideas", None), ("syllabus", None),
                     ("syllabus_mode", None), ("topic_id", None), ("lesson", None), ("test", None),
                     ("result", None), ("plan", None), ("plan_mode", None), ("chosen_title", None),
                     ("section_id", None), ("section_guide", None), ("section_test", None),
                     ("section_result", None), ("help_answer", None), ("sources", None), ("ideas_info", None), ("lesson_mode", None), ("video_lang", "English"), ("extra_tried", None)]:
    S.setdefault(key, default)


ui.inject_css()


def status_chip(passed, unlocked):
    if passed:
        return '<span class="pm-status pm-ok">Passed</span>'
    if unlocked:
        return '<span class="pm-status pm-open">Open</span>'
    return '<span class="pm-status pm-lock">Locked</span>'


def go(view):
    S.view = view
    st.rerun()


def heading(text, level=2):
    """A heading without the web-address anchor (that is where the '#3-choose...' came from)."""
    if level == 1:
        st.markdown(ui.page_header(text, S.get("view")), unsafe_allow_html=True)
        return
    show = st.subheader
    try:
        show(text, anchor=False)
    except TypeError:
        show(text)


def badge(text):
    return f'<span class="pm-badge">{html.escape(str(text))}</span>'


def show_diagram(d):
    st.markdown(f"**{d['title']}**")
    st.graphviz_chart(diagrams.dot_for_diagram(d))
    if d.get("explain"):
        st.caption(d["explain"])


def question_label(i, q):
    """Show the picture of a question (if it has one) and return the text for its answer buttons."""
    if q.get("diagram"):
        st.markdown(f"**{i + 1}. Look at this diagram:** {q['diagram']['title']}")
        st.graphviz_chart(diagrams.dot_for_diagram(q["diagram"]))
    return f"**{i + 1}. {q['question']}**"


def video_help(topic_title, searches, picture_searches=()):
    """YouTube search links and textbook-picture links. We never invent individual video addresses."""
    language = S.get("video_lang") or "English"
    st.markdown("**Search YouTube for these** (the links open a YouTube search, so they always work)")
    for query in list(searches) or [f"{topic_title} explained simply"]:
        st.markdown(f"- [{query}]({diagrams.youtube_search_url(query, language)})")
    st.markdown("**Well-known free teaching sources** (opens a search for this topic on that channel)")
    st.markdown("  |  ".join(f"[{name}]({url})" for name, url in diagrams.channel_links(topic_title, language)))
    if picture_searches:
        st.markdown("**Standard textbook diagrams** (circuit symbols, waveforms and block diagrams)")
        for query in picture_searches:
            links = "  |  ".join(f"[{name}]({url})" for name, url in diagrams.image_links(query))
            st.markdown(f"- {query}: {links}")
    st.caption(f"Videos are searched in {language}. You can change the language in the left menu. "
               "I cannot check every video, so watch the first two minutes: pick one that is clear, "
               "10 to 25 minutes long, and matches your topic. Pause and make notes.")


PRIVACY_NOTICE = """
**What Ideopal stores about you**
- Your name, roll number and a scrambled (hashed) password. The password itself is never stored.
- Your branch, domain, the project you chose, your plan, build notes and the drafts you write (paper, book, review slides).
- Your test answers, scores, and exam rule violations (leaving the exam window, time-outs).
- Pictures you upload as evidence of your build, and your answers to the check-in questions.
- Reports you send about faulty questions.

**Who can see it**
- You. Your project guide or staff with the staff password can see your progress, scores, violations and evidence.
- Google (the AI service) receives your project text and any evidence picture so it can write guides and check-ins.
  Your name, roll number and password are not sent.

**Your choices**
- You can download everything stored about you, and delete your account and all of it, at any time, from "Privacy and data".
- Your college decides how long records are kept for marking. Ask your guide.

This notice is a plain summary. Your college should check it against its own policy and the Indian data protection rules.
"""

RESET_KEYS = ("ideas", "syllabus", "syllabus_mode", "topic_id", "lesson", "test", "result", "plan", "plan_mode",
              "chosen_title", "section_id", "section_guide", "section_test", "section_result", "help_answer",
              "sources", "ideas_info", "extra_tried", "paper_demo", "book_demo", "prep_demo", "staff_ok")


def refresh_student():
    S.student = db.get_student(S.student["id"])


# ---------------------------------------------------------------------------
# Sign in (roll number + password)
# ---------------------------------------------------------------------------
COOKIE = "pmai_s"


def _browser_cookie():
    """The sign-in token from the cookie, or from the page address if the cookie could not be set."""
    token = None
    try:
        token = st.context.cookies.get(COOKIE)
    except Exception:
        pass
    if not token:
        try:
            token = st.query_params.get(COOKIE)
        except Exception:
            token = None
    return token


def restore_login():
    """After a refresh Streamlit forgets the session. If the browser still holds a valid sign-in cookie, sign in again."""
    if S.get("student") is not None or (S.get("restore_tries") or 0) >= 3:
        return
    # The browser may not have sent its cookie on the very first run after a reboot, so try on the first three runs
    S.restore_tries = (S.get("restore_tries") or 0) + 1
    token = _browser_cookie()
    student = db.student_for_login_session(token)
    if student:
        db.extend_login_session(token)
        S.cookie_token = token          # keep it, so the cookie and address are set again on this run
        S.student = student
        S.view = "home" if student.get("idea") else "ideas"


def cookie_script():
    """Keeps the browser signed in: sets the cookie (and a copy in the page address) on every run while signed in, and
    clears both once on sign-out. Setting it every run means one missed attempt can never leave the browser without it."""
    token = S.get("cookie_token")
    if token is None:
        return
    if token == "":
        S.cookie_token = None
        try:
            if COOKIE in st.query_params:
                del st.query_params[COOKIE]
        except Exception:
            pass
        js = f"window.parent.document.cookie='{COOKIE}=; path=/; max-age=0; SameSite=Lax';"
    else:
        try:
            if st.query_params.get(COOKIE) != token:
                st.query_params[COOKIE] = token
        except Exception:
            pass
        js = f"window.parent.document.cookie='{COOKIE}={token}; path=/; max-age={db.SESSION_DAYS * 86400}; SameSite=Lax';"
    ui.run_script("<script>try{" + js + "}catch(e){}</script>")


def end_login():
    """Sign out: forget the cookie token, clear the cookie and the session."""
    db.end_login_session(S.get("cookie_token") or _browser_cookie())
    S.cookie_token = ""
    for k in ("student",) + RESET_KEYS:
        S[k] = None
    S.view = "ideas"


def start_session(student, new_account):
    for k in RESET_KEYS:
        S[k] = None
    S.cookie_token = db.create_login_session(student["id"])
    S.student = student
    S.view = "ideas" if (new_account or not student["idea"]) else "home"
    st.rerun()


def _logo(dark=None):
    name = "logo_light.png" if (ui.theme_name() == "dark" if dark is None else dark) else "logo.png"
    return str(Path(__file__).with_name("assets") / name)


def top_bar(show_buttons=True):
    with st.container(key="pm_nav") if show_buttons else st.container():
        c1, c2, c3 = st.columns([5, 1.3, 1.6], vertical_alignment="center")
        with c1:
            st.markdown(ui.logo_html(84), unsafe_allow_html=True)
        if show_buttons:
            if c2.button("Log in", key="top_login", use_container_width=True):
                S.auth_step, S.auth_first = "auth", "login"
                st.rerun()
            if c3.button("Get started", key="top_start", type="primary", use_container_width=True):
                S.auth_step, S.auth_first = "auth", "create"
                st.rerun()


def intro_view():
    """Page 1: what Ideopal is. The student reads this first, then goes on to log in or create an account."""
    st.markdown('<h1 class="pm-sr">Ideopal: your project mentor</h1>', unsafe_allow_html=True)
    top_bar()
    st.markdown(ui.hero_html(), unsafe_allow_html=True)
    st.markdown("<style>.st-key-intro_cta{margin:.4rem 0 1rem}</style>", unsafe_allow_html=True)
    with st.container(key="intro_cta"):
        _, b1, b2, _ = st.columns([2, 1.3, 1.5, 2], gap="medium")
        if b1.button("Get started", key="intro_start", type="primary", use_container_width=True):
            S.auth_step, S.auth_first = "auth", "create"
            st.rerun()
        if b2.button("I have an account", key="intro_login", use_container_width=True):
            S.auth_step, S.auth_first = "auth", "login"
            st.rerun()
    st.markdown(ui.stats_html(), unsafe_allow_html=True)
    st.markdown(ui.section_html("What you get", "One mentor for the whole project",
                                "Everything a B.Tech student needs between choosing a topic and showing the working result.")
                + ui.features_html(), unsafe_allow_html=True)
    st.markdown(ui.section_html("How it works", "From a blank page to a finished project") + ui.flow_html(),
                unsafe_allow_html=True)
    st.markdown(ui.section_html("Playground", "Learn by doing, like a playground",
                                "Each section gives you the code, tells you how to run it and what output to expect. "
                                "Change a value, run it again, and see what happens. Then take a short test to lock it in."),
                unsafe_allow_html=True)
    st.markdown(ui.code_window_html(), unsafe_allow_html=True)
    with st.container(key="pm_cta"):
        st.markdown("## Ready to build something real?")
        st.markdown("It takes a minute. You only need your name and roll number.")
        if st.button("Create my account", key="intro_bottom"):
            S.auth_step, S.auth_first = "auth", "create"
            st.rerun()
    st.markdown('<div class="pm-foot">Ideopal: an AI mentor for B.Tech final-year and mini projects.</div>', unsafe_allow_html=True)


def temporary_storage_warning():
    """Shown to everyone while accounts would be lost on the next restart, so nobody trusts a store that is wiped."""
    if db.is_temporary():
        st.error("**Warning: accounts on this site are temporary.** The site is saving data on a disk that is erased every time it "
                 "restarts or updates, so your account and projects can disappear. The site owner must connect the permanent database "
                 "(add DATABASE_URL in the app's Secrets, see ONLINE_DATABASE.md). Until then, do not rely on this account.")


def sign_in_view():
    """Page 2: log in or create an account, with a short guide to finding your way around."""
    if S.get("auth_step", "intro") == "intro" and not os.environ.get("PMAI_SKIP_INTRO"):
        intro_view()
        return
    st.markdown('<h1 class="pm-sr">Ideopal: log in or create an account</h1>', unsafe_allow_html=True)
    top_bar(show_buttons=False)
    temporary_storage_warning()
    left, right = st.columns([1.05, 1], gap="large")
    with left:
        st.markdown('<div class="pm-auth-title">Welcome to Ideopal</div>', unsafe_allow_html=True)
        st.caption("Log in, or make an account the first time. Only you can open it, with your password.")
        names = ["Log in", "Create account"]
        if S.get("auth_first") == "create":
            names.reverse()
        tabs = dict(zip(names, st.tabs(names)))
        with tabs["Log in"]:
            with st.form("login"):
                roll = st.text_input("Roll number", key="login_roll")
                password = st.text_input("Password", type="password", key="login_password")
                submitted = st.form_submit_button("Log in", type="primary")
            if submitted:
                if not roll.strip() or not password:
                    st.error("Please enter your roll number and password.")
                else:
                    student, error = db.login(roll, password)
                    if error:
                        st.error(error)
                    else:
                        start_session(student, new_account=False)
        with tabs["Create account"]:
            with st.expander("Read the privacy notice"):
                st.markdown(PRIVACY_NOTICE)
            with st.form("register"):
                name = st.text_input("Your name", key="reg_name")
                roll = st.text_input("Roll number", key="reg_roll")
                password = st.text_input(f"Choose a password (at least {auth.MIN_LENGTH} characters)",
                                         type="password", key="reg_password")
                confirm = st.text_input("Type the password again", type="password", key="reg_confirm")
                agree = st.checkbox("I have read the privacy notice above and I accept it", key="reg_agree")
                created = st.form_submit_button("Create account", type="primary")
            if created:
                error = (None if name.strip() else "Please enter your name.") or auth.check_roll(roll) \
                    or auth.check_new_password(password, confirm) \
                    or (None if agree else "Please tick the box to accept the privacy notice.")
                if error:
                    st.error(error)
                else:
                    student, error = db.create_account(name, roll, password)
                    if error:
                        st.error(error)
                    else:
                        db.set_consent(student["id"])
                        start_session(db.get_student(student["id"]), new_account=not student["idea"])
        if not os.environ.get("PMAI_SKIP_INTRO") and st.button("Back to the introduction", key="auth_back"):
            S.auth_step = "intro"
            st.rerun()
    with right:
        with st.container(border=True):
            st.markdown("##### How to find your way around")
            st.caption("After you log in, the menu on the left takes you through these, in order.")
            st.markdown(ui.nav_steps_html(), unsafe_allow_html=True)
            st.caption("Light or dark: open the menu at the top right, then Settings, then Theme.")


def consent_view():
    """Accounts made before the privacy notice existed must accept it once before continuing."""
    st.title("Privacy notice")
    st.markdown(PRIVACY_NOTICE)
    c1, c2 = st.columns(2)
    if c1.button("I accept and continue", type="primary", key="accept_privacy"):
        db.set_consent(S.student["id"])
        S.student = db.get_student(S.student["id"])
        st.rerun()
    if c2.button("Log out", key="decline_privacy"):
        end_login()
        st.rerun()


def privacy_view():
    heading("Privacy and data", level=1)
    st.markdown(PRIVACY_NOTICE)
    st.caption("Where your data is kept: " + ("in this app's permanent online database, so it stays after the app restarts."
                                              if db.storage_kind() == "online" else
                                              "in the pmai.db file on the computer or server that runs this app."))
    st.subheader("Download your data")
    data = db.export_student_data(S.student["id"])
    st.download_button("Download everything stored about me (JSON)", json.dumps(data, indent=2, default=str),
                       file_name=f"{S.student['roll_no']}_my_data.json", mime="application/json", key="dl_my_data")
    st.subheader("Delete my account")
    st.write("This removes your account, progress, drafts, evidence and reports for good. It cannot be undone. "
             "Download your drafts first if you want to keep them.")
    typed = st.text_input(f"Type your roll number ({S.student['roll_no']}) to confirm", key="delete_confirm")
    if st.button("Delete my account and all my data", key="delete_account"):
        if typed.strip().upper() != S.student["roll_no"].upper():
            st.error("The roll number does not match. Nothing was deleted.")
        else:
            db.delete_student(S.student["id"])
            end_login()
            st.rerun()
    if st.button("Back to home", key="privacy_back"):
        go("home")


# ---------------------------------------------------------------------------
# Software tools: what to install for the branch and domain, with links and steps
# ---------------------------------------------------------------------------
def _tool_cards(tools, prefix):
    for t in tools:
        with st.expander(f"{t['name']}  ({t['cost']})"):
            st.write(t["what"])
            for n, step in enumerate(t["steps"], 1):
                st.write(f"{n}. {step}")
            st.link_button(f"Open the official page", t["url"], key=f"{prefix}_{t['id']}")


def _plan_software(items):
    """Each software line of the plan, with its official link and install steps (or a search link if we do not know it)."""
    import toolguide
    for n, line in enumerate(items):
        ids = toolguide.match(line)
        with st.expander(f"{toolguide.short_name(line)}"):
            st.write(line)
            if not ids:
                st.write("Download it from the maker's official site. Search for it and pick the official page.")
                st.link_button("Search for the official download", toolguide.search_url(line), key=f"swp_{n}_search")
            for i in ids:
                t = toolguide.TOOLS[i]
                st.markdown(f"**{t['name']}** ({t['cost']})")
                for k, step in enumerate(t["steps"], 1):
                    st.write(f"{k}. {step}")
                st.link_button("Open the official page", t["url"], key=f"swp_{n}_{i}")


def _after_project_change():
    refresh_student()
    for k in RESET_KEYS:
        S[k] = None


def _brief_docs(student_id, plan_key):
    return db.load_document(student_id, "problem", plan_key), db.load_document(student_id, "basepapers", plan_key)


def _base_refs(plan_key):
    import basepapers
    _, bp = _brief_docs(S.student["id"], plan_key)
    return basepapers.as_references((bp or {}).get("papers"))


def project_brief_ui(student, idea, branch, domain, key):
    """Problem statement, base papers and the project brief PDF for ONE project. Works for any project in the list, current or not."""
    import basepapers, problem, projectpdf
    pkey = idea.get("title", "")
    plan, _ = db.load_plan(student["id"], pkey)
    brief, papers = _brief_docs(student["id"], pkey)

    st.markdown("**Problem statement and proposed statement**")
    if brief:
        if brief.get("draft"):
            st.caption("This is a quick draft built from your idea. Press Rewrite with AI for a fuller one, and edit it as you like.")
        text = st.text_area("Problem statement", brief["statement"], height=150, key=f"ps_{key}")
        prop = st.text_area("Proposed statement", brief.get("proposed", ""), height=130, key=f"pp_{key}")
        abst = st.text_area("Abstract", brief.get("abstract", ""), height=170, key=f"pa_{key}")
        if st.button("Save my edits", key=f"psave_{key}"):
            db.save_document(student["id"], "problem", pkey, dict(brief, statement=text, proposed=prop, abstract=abst, draft=False))
            st.success("Saved.")
    c1, c2 = st.columns(2)
    if c1.button("Rewrite with AI" if brief else "Write problem statement, proposed statement and abstract", key=f"pw_{key}"):
        with st.spinner("Writing..."):
            db.save_document(student["id"], "problem", pkey, problem.write(idea, domain, branch, plan))
        st.rerun()

    st.markdown("**IEEE base papers**")
    if papers and papers.get("papers"):
        for n, p in enumerate(papers["papers"], 1):
            with st.expander(f"{n}. {p['title']} ({p.get('year', '')})"):
                st.write(f"**Authors:** {', '.join(p.get('authors') or []) or 'not listed'}")
                st.write(f"**Venue:** {p.get('venue', '')}" + (f", vol. {p['volume']}" if p.get("volume") else "") +
                         (f", pp. {p['pages']}" if p.get("pages") else ""))
                st.markdown(f"[IEEE DOI link]({p['url']})  |  [Semantic Scholar]({p.get('s2_url') or p['url']})")
                st.write(f"**Core problem:** {p.get('problem', '')}")
                st.write(f"**Methodology:** {p.get('method', '')}")
                st.write(f"**Key results:** {p.get('results', '')}")
                st.code(p.get("citation", ""), language=None)
        st.write("**Comparative synthesis:** " + papers.get("synthesis", ""))
    elif papers and papers.get("error"):
        st.warning(papers["error"])
    st.markdown(f"[Search IEEE Xplore yourself]({basepapers.xplore_link(idea, domain)})")
    if c2.button("Find 3 to 4 IEEE base papers" if not papers else "Find base papers again", key=f"pf_{key}"):
        with st.spinner("Searching IEEE papers. This can take up to a minute..."):
            found, error = basepapers.find(idea, domain, plan, count=4, ask_json=llm.ask_json, has_key=llm.has_key)
            if found:
                basepapers.enrich(found)
                found, synthesis = basepapers.analyse(idea, found, llm.ask_json, llm.has_key, plan)
                db.save_document(student["id"], "basepapers", pkey, {"papers": found, "synthesis": synthesis, "error": ""})
            else:
                db.save_document(student["id"], "basepapers", pkey, {"papers": [], "synthesis": "", "error": error})
        st.rerun()
    brief, papers = _brief_docs(student["id"], pkey)
    st.download_button("Download project brief (PDF)", projectpdf.project_pdf(student, idea, branch, domain, brief, papers, plan,
                                           db.load_document(student["id"], "details", "") or {}),
                       file_name=f"{student['roll_no']}_project_brief.pdf", mime="application/pdf", key=f"pdfb_{key}")
    st.caption("The PDF holds the problem statement, proposed statement, software, abstract and base papers. Parts you have not "
               "written yet say so.")


def projects_view():
    student = S.student
    heading("My projects", level=1)
    projects = db.list_projects(student["id"])
    st.write(f"You can keep up to **{db.max_projects()}** projects. You have **{len(projects)}**. "
             "Switching never loses work: each project keeps its own plan, build sections, proofs, paper and book.")
    if not projects:
        st.info("No projects yet. Choose an idea in Project ideas.")
    for p in projects:
        idea, prog = p["idea"], db.project_progress(student["id"], p["plan_key"])
        with st.container(border=True):
            st.markdown(f"**{idea.get('title', 'Untitled')}**" + ("  (current project)" if p["current"] else ""))
            st.caption(f"{p.get('branch') or ''}, {p.get('domain') or ''}  |  {categories.tag_line(idea)}  |  started {str(p['created_at'])[:10]}")
            bits = [("Plan made" if prog["plan"] else "Plan not made yet"), f"{prog['sections']} build section(s) opened",
                    f"{prog['proofs']} proof(s) submitted"]
            if prog["paper"]:
                bits.append("paper written")
            if prog["book"]:
                bits.append("book written")
            st.write(", ".join(bits) + ".")
            with st.expander("Problem statement, base papers and project PDF"):
                project_brief_ui(student, idea, p.get("branch") or student.get("branch"), p.get("domain") or student.get("domain"),
                                 f"proj{p['id']}")
            c1, c2 = st.columns(2)
            if not p["current"] and c1.button("Open this project", key=f"openp_{p['id']}", type="primary"):
                db.switch_project(student["id"], p["id"])
                _after_project_change()
                go("home")
            if p["current"] and c1.button("Continue this project", key=f"contp_{p['id']}", type="primary"):
                go("home")
            with c2.popover("Delete this project", icon=":material/delete:"):
                st.warning("This permanently deletes this project's plan, build sections, proofs, paper and book. "
                           "Your foundation topics and test scores are kept. It cannot be undone.")
                sure = st.checkbox("Yes, delete it", key=f"surep_{p['id']}")
                if st.button("Delete now", key=f"delp_{p['id']}", disabled=not sure):
                    db.delete_project(student["id"], p["id"])
                    _after_project_change()
                    S.view = "projects"
                    st.rerun()
    if len(projects) < db.max_projects():
        if st.button("Start a new project", key="newproj", icon=":material/add:"):
            go("ideas")
    else:
        st.caption("You are at the limit. Delete a project to start another.")


def _hw_cards(ids, prefix, expand_first=False):
    import hardware_guide as hw
    for k, i in enumerate(ids):
        h = hw.HW[i]
        with st.expander(f"{h['name']}: {h['what']}", expanded=expand_first and k == 0):
            for n, step in enumerate(h["steps"], 1):
                st.write(f"{n}. {step}")
            st.markdown("**Test it**")
            code_words = ("void ", "#include", "import ", "module ", "HAL_", "AT+")
            if any(w in h["test"] for w in code_words):
                lang = "python" if "import " in h["test"] and "#include" not in h["test"] else "cpp"
                st.code(h["test"], language=lang)
            else:
                st.write(h["test"])
            st.success(f"You should see: {h['expect']}")
            st.warning(f"If it fails: {h['fails']}")
            if h["safety"]:
                st.error(f"Safety: {h['safety']}")


def tools_view():
    import toolguide, labguide
    import hardware_guide as hw
    heading("Learning environment, software and hardware", level=1)
    st.write("Set up in this order: your computer, then software, then hardware. Each step says what to do, what you should see, "
             "and what to try if it does not work. Take a screenshot at each check and keep it as proof.")
    branches = list(BRANCHES.keys())
    my_branch = S.student.get("branch")
    b = st.selectbox("Branch", branches, index=branches.index(my_branch) if my_branch in branches else 0, key="tools_branch")
    domains = BRANCHES[b]
    my_domain = S.student.get("domain")
    d = st.selectbox("Domain", domains, index=domains.index(my_domain) if my_domain in domains else 0, key="tools_domain")
    plan = (S.get("plan") if (b, d) == (my_branch, my_domain) else None) or None
    t_lab, t_soft, t_hard, t_check = st.tabs(["1. Lab 0: your computer", "2. Software", "3. Hardware", "4. Check my setup"])
    with t_lab:
        st.subheader("Set up your learning environment")
        for n, (title, detail, cmd) in enumerate(labguide.COMPUTER_STEPS, 1):
            with st.expander(f"Step {n}. {title}", expanded=n == 1):
                st.write(detail)
                if cmd:
                    st.code(cmd, language="powershell")
        st.subheader("Your checklist")
        for n, (title, detail) in enumerate(labguide.learning_path(b, d, plan), 1):
            st.checkbox(f"{title}", key=f"lab0_{n}", help=detail)
    with t_soft:
        st.write("Install only what your project needs. Start with the first group. Every link goes to the tool's official site.")
        first, second, third = toolguide.plan_for(b, d)
        st.subheader("For everyone")
        _tool_cards(first, "tg1")
        st.subheader(f"For {b}")
        _tool_cards(second, "tg2")
        st.subheader(f"For {d}")
        _tool_cards(third, "tg3")
        st.subheader("Check that it works")
        st.caption("Open PowerShell and run these. Each one should print a version number.")
        st.code("\n".join(toolguide.CHECK_COMMANDS), language="powershell")
        for tip in toolguide.TIPS:
            st.write(f"- {tip}")
    with t_hard:
        ids = labguide.hardware_ids(b, d, plan)
        if not ids:
            st.info(f"{d} projects usually need only a computer, so there is no hardware to set up. "
                    "If your plan uses a board or sensor, pick it below.")
        else:
            st.write("Your own parts list is used when you have a plan. Work from the top: basics first, then boards, then sensors.")
            for x in labguide.HARDWARE_COMMON:
                st.write(f"- {x}")
            _hw_cards(ids, "hw", expand_first=True)
        others = [k for k in hw.HW if k not in ids]
        if others:
            pick = st.multiselect("Add other parts you use", others, format_func=lambda k: hw.HW[k]["name"], key="hw_more")
            _hw_cards(pick, "hwx")
        st.subheader("Safety rules")
        for x in labguide.SAFETY:
            st.write(f"- {x}")
    with t_check:
        st.write("Download this small file, save it in your project folder, and run it in PowerShell. "
                 "It only reads version numbers and lists what is installed and what is missing.")
        st.download_button("Download check_my_setup.py", labguide.check_script(b, d, plan), file_name="check_my_setup.py",
                           mime="text/x-python", key="dl_check")
        st.code("python check_my_setup.py", language="powershell")
    st.download_button("Download the whole guide (text file)", labguide.as_text(b, d, plan), file_name="lab0_setup_guide.txt",
                       mime="text/plain", key="dl_tools")
    st.caption("Links could not all be re-checked after publishing. If a page has moved, search the tool's name on the vendor's site.")


FEEDBACK_ASK = ("Help us improve Ideopal", "It takes one minute. Your answers go to the team that builds Ideopal.")


def feedback_form(key, student_id=None):
    """The feedback form, used by signed-in users and by visitors on the sign-in page."""
    with st.form(f"fb_{key}", clear_on_submit=True):
        role = st.radio("I am a", db.FEEDBACK_ROLES, horizontal=True, key=f"fb_role_{key}")
        overall = st.slider("How do you feel about Ideopal overall? (1 = poor, 5 = excellent)", 1, 5, 4, key=f"fb_all_{key}")
        ratings = {a: st.slider(a, 1, 5, 4, key=f"fb_{key}_{n}") for n, a in enumerate(db.FEEDBACK_ASPECTS)}
        liked = st.text_area("What did you like?", key=f"fb_like_{key}", max_chars=1500)
        improve = st.text_area("What was confusing or did not work?", key=f"fb_imp_{key}", max_chars=1500)
        suggestion = st.text_area("Your suggestions: what should we add or change?", key=f"fb_sug_{key}", max_chars=2000)
        sent = st.form_submit_button("Send feedback")
    if sent:
        if not (liked.strip() or improve.strip() or suggestion.strip()) and overall == 4 and all(v == 4 for v in ratings.values()):
            st.info("Change a rating or write a line, then send.")
        else:
            db.add_feedback(student_id, role, overall, ratings, liked, improve, suggestion, S.get("view") or "")
            st.success("Thank you. Your feedback was saved.")


def feedback_view():
    heading("Your feedback", level=1)
    st.write("Tell us how Ideopal feels to use and what to improve. Students, teachers and other visitors can all answer.")
    feedback_form("main", S.student["id"])


def guest_feedback():
    with st.expander("Give feedback without logging in"):
        feedback_form("guest", None)


# ---------------------------------------------------------------------------
# Home: where am I, and what is next
# ---------------------------------------------------------------------------
def fdomain(student=None):
    """The key for this student's foundations: the domain, with its own easier version for a Minor project."""
    student = student or S.student
    return categories.foundation_domain(student["domain"], student.get("idea"))


def adopt_old_foundations():
    """Before, foundations were shared by everyone in a domain. Give a student's existing progress to the project they have now,
    once, so nothing is lost. Any project chosen after that starts with fresh foundations."""
    student = S.get("student")
    if not student or not student.get("idea") or not student.get("domain"):
        return
    done_key = (student["id"], student["domain"], (student["idea"] or {}).get("title"))
    if S.get("adopt_done") == done_key:
        return                      # already checked for this project in this session: saves database trips on every click
    S.adopt_done = done_key
    old = categories.foundation_domain(student["domain"], {"category": student["idea"].get("category")})
    new = fdomain(student)
    if old != new:
        db.adopt_old_foundations(student["id"], old, new)


def saved_syllabus():
    """The foundation syllabus if it already exists. Never calls the AI."""
    return S.syllabus or db.load_syllabus(fdomain())


def journey():
    """Return the stages with their state, and the view the Continue button should open."""
    student = S.student
    stages, target = [], "ideas"
    has_idea = bool(student.get("idea"))
    stages.append(("Project idea", "Chosen" if has_idea else "Not chosen yet", has_idea))

    syllabus = saved_syllabus() if has_idea else None
    found_done, found_text = False, "Not started"
    if syllabus:
        mode = S.syllabus_mode or "saved"
        status = progress.topic_status(student["id"], foundation.track_key(fdomain(student), mode), syllabus)
        passed = sum(1 for t in status if t["passed"])
        found_done = progress.all_passed(status)
        found_text = f"{passed} of {len(status)} topics passed"
    stages.append(("Foundations", found_text, found_done))

    plan_done, plan_text = False, "Locked until foundations are done" if not found_done else "Not started"
    if has_idea and found_done:
        plan, _ = db.load_plan(student["id"], buildguide.plan_key(student["idea"]))
        if plan:
            track_name = buildguide.build_track(student["idea"], "live")
            status = progress.topic_status(student["id"], track_name, {"topics": plan["sections"]})
            passed = sum(1 for t in status if t["passed"])
            plan_done = progress.all_passed(status)
            plan_text = f"{passed} of {len(status)} sections built"
    stages.append(("Plan and build", plan_text, plan_done))
    for label, kind, locked_text in (("IEEE paper", "paper", "Opens after the build"),
                                     ("Project report" if categories.of(student.get("idea")) == categories.MINOR else "Project book",
                                      "book", "Opens after the build")):
        have = bool(plan_done and db.load_document(student["id"], kind, buildguide.plan_key(student["idea"])))
        stages.append((label, "Draft ready" if have else ("Not written yet" if plan_done else locked_text), have))

    if has_idea:
        target = "final" if (found_done and stages[2][2]) else ("plan" if found_done else "topics")
    return stages, target


def _fraction(text):
    import re
    m = re.search(r"(\d+) of (\d+)", text)
    return f"{m.group(1)}/{m.group(2)}" if m else "0"


def home_view():
    student = S.student
    temporary_storage_warning()
    stages, target = journey()
    finished = sum(1 for _, _, d in stages if d)
    next_text = {"ideas": "Choose your project idea to begin.", "topics": "Next: work through your foundation topics.",
                 "plan": "Next: open your plan and start building.", "final": "Next: write your paper and project book."}
    st.markdown(ui.dash_header(student["name"].split()[0], round(100 * finished / len(stages)),
                               next_text.get(target, "Pick up where you left off.")), unsafe_allow_html=True)
    idea = student.get("idea")
    st.markdown(ui.tiles_html([
        ("Stages", f"{finished}/{len(stages)}", "complete"),
        ("Foundations", _fraction(stages[1][1]) if idea else "-", stages[1][1] if idea else "Choose a project first"),
        ("Build sections", _fraction(stages[2][1]) if idea else "-", stages[2][1] if idea else "Choose a project first"),
        ("Project type", categories.of(idea).title() if idea else "Not chosen", categories.tag_line(idea) if idea else "Pick one in Project ideas"),
    ]), unsafe_allow_html=True)
    rows = []
    for n, (label, text, done) in enumerate(stages, 1):
        low = text.lower()
        if done:
            state, word = "done", "Complete"
        elif low.startswith(("not ", "opens after", "locked")):
            state, word = "", "Locked" if ("opens after" in low or "locked" in low) else "Not started"
        else:
            state, word = "doing", "In progress"
        rows.append(f'<li class="{state}"><span class="n">{"&#10003;" if done else n}</span><div class="t">{html.escape(label)} '
                    f'<span class="pm-status {"pm-ok" if done else ("pm-open" if state == "doing" else "pm-lock")}">{word}</span></div>'
                    f'<div class="d">{html.escape(text)}</div></li>')
    st.markdown('<ol class="pm-rail">' + "".join(rows) + "</ol>", unsafe_allow_html=True)
    st.markdown(f'<div class="pm-count">{finished} of {len(stages)} stages complete</div>', unsafe_allow_html=True)
    st.write("")

    if student.get("idea"):
        idea = student["idea"]
        with st.container(border=True):
            st.markdown(f"##### Your project: {idea['title']}")
            st.caption(f"{student['branch']}  |  {student['domain']}")
            st.write(idea.get("outcome", ""))
            needs = idea.get("materials_needed") or idea.get("key_components") or []
            if needs:
                st.markdown("**You will need:** " + ", ".join(needs))
        if student.get("idea"):
            with st.expander("Problem statement, IEEE base papers and project PDF"):
                project_brief_ui(student, student["idea"], student.get("branch"), student.get("domain"), "home")
        c1, c2, c3 = st.columns(3)
        if c1.button("Continue where I left off", type="primary"):
            go(target)
        if c2.button("See materials and plan"):
            S.plan = None
            go("plan")
        if c3.button("Choose a different project"):
            go("ideas")
    else:
        st.info("You have not chosen a project yet.")
        if st.button("Find my project", type="primary"):
            go("ideas")


# ---------------------------------------------------------------------------
# Stage 1: choose branch, domain and project idea
# ---------------------------------------------------------------------------
@st.cache_data(ttl=6 * 3600, show_spinner=False)
def _live_prices_cached(item):
    return parts.live_prices(item)


def _live_rows(plan):
    return parts.apply_live(parts.parts_list(plan), lookup=_live_prices_cached)


def run_ideas(branch, domain, skills, budget, num_ideas, use_web, add_more=False, style="", refresh=False,
              category="major", year="", topic=""):
    """Run the idea writer in a helper thread, so the page can show a live timer and the current step."""
    import threading
    box = {"stage": "Starting", "done": 0, "info": {}}
    existing = list(S.ideas or []) if add_more else []
    avoid = [i["title"] for i in (S.ideas or [])] if (add_more or refresh) else []

    def work():
        try:
            box["result"] = agent.generate_ideas(
                branch, domain, skills, budget, num_ideas, use_web=use_web, info=box["info"], avoid_titles=avoid,
                style=style, category=category, year=year, topic=topic, progress=lambda done, want: box.update(done=done),
                status=lambda text: box.update(stage=text))
        except Exception as error:
            box["error"] = error

    bar = st.progress(0.0, text="Starting...")
    started = time.time()
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    try:
        while thread.is_alive() and time.time() - started < config.IDEAS_TIME_LIMIT:
            elapsed = int(time.time() - started)
            bar.progress(min(box["done"] / num_ideas, 1.0),
                         text=f"{box['stage']}...  {box['done']} of {num_ideas} ideas ready  ({elapsed // 60}:{elapsed % 60:02d})")
            thread.join(0.5)
        if thread.is_alive():
            st.error("Google is taking too long to answer, so I stopped waiting. This usually means the free Google key is "
                     "busy or out of quota for now. Wait a minute and try again, or untick the web search option. "
                     "Details are printed in the black window.")
            return False
        if "error" in box:
            st.error(f"Could not get ideas: {box['error']}")
            return False
        ideas, mode = box["result"]
        for idea in ideas:
            idea["budget_choice"] = budget
        db.save_ideas(S.student["id"], domain, ideas)         # every idea stays saved, even after a refresh
        S.ideas = agent.sort_hardest_first(db.saved_ideas(S.student["id"], domain, category, year))
        S.ideas_category = (category, year)
        S.ideas_domain = domain
        S.ideas_info = box["info"]
        if mode == "demo":
            st.warning("Demo mode: no API key found, so these are sample ideas.")
        return True
    finally:
        bar.empty()


def idea_card(i, idea, branch, domain, number=None, kp=""):
    student = S.student
    with st.container(border=True):
        st.markdown(f"#### {number or i + 1}. {idea['title']}")
        tags = [categories.label(idea),
                f"Difficulty: {idea['difficulty']}" if idea.get("difficulty") else "",
                f"Cost: Rs. {idea['estimated_cost_inr']}" if idea.get("estimated_cost_inr") else ""]
        st.markdown("".join(badge(t) for t in tags if t), unsafe_allow_html=True)
        st.write(f"**Problem:** {idea['problem']}")
        st.write(f"**What is new:** {idea['novelty']}")
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**You will need**")
            parts = idea.get("materials_needed") or idea.get("key_components") or ["Software only"]
            st.markdown("\n".join(f"- {p}" for p in parts))
        with c2:
            st.markdown("**Software**")
            st.markdown("\n".join(f"- {p}" for p in (idea.get("software_needed") or ["Not specified"])))
        with c3:
            st.markdown("**Skills**")
            st.markdown("\n".join(f"- {p}" for p in (idea.get("skills_needed") or ["Not specified"])))
        st.write(f"**Outcome:** {idea['outcome']}")
        if idea.get("inspired_by"):
            st.caption(f"Inspired by: {idea['inspired_by']}")
        st.download_button("Download this idea (PDF)", ideapdf.ideas_pdf([idea], student, domain, branch),
                           file_name=f"{student['roll_no']}_idea_{i + 1}.pdf", mime="application/pdf", key=f"{kp}pdf_{i}")
        if st.button("Choose this project to build it", key=f"{kp}choose_{i}", type="primary"):
            if not db.choose_project(student["id"], branch, domain, idea):
                st.error(f"You already have {db.max_projects()} projects, which is the limit. Delete one in My projects to make room.")
            else:
                refresh_student()
                S.syllabus = None
                S.plan = S.section_guide = S.section_test = None
                go("home")


def ideas_view():
    student = S.student
    heading("New project ideas", level=1)
    st.caption("Choose your branch, domain and budget. I will suggest fresh project ideas that fit, with what each one needs.")
    saved_idea = student.get("idea") or {}
    cat_keys = [categories.MAJOR, categories.MINOR]
    st.markdown('<div class="pm-step">Step 1</div>', unsafe_allow_html=True)
    choice = st.radio("What kind of project is it?", [categories.CHOICES[k] for k in cat_keys],
                      index=cat_keys.index(categories.of(saved_idea)), key="project_category")
    category = next(k for k in cat_keys if categories.CHOICES[k] == choice)
    year = ""
    if category == categories.MINOR:
        year = st.selectbox("Which year are you in?", categories.YEARS, key="minor_year",
                            index=categories.YEARS.index(saved_idea.get("study_year")) if saved_idea.get("study_year") in categories.YEARS else 0)
        st.caption("A minor project is small and focused: a simple build, low cost, and a shorter report.")
    else:
        st.caption("A major project is your final-year (4-2) project: new and innovative, with an IEEE paper "
                   "and a full project book.")
    if S.get("ideas") and S.get("ideas_category") and S.ideas_category != (category, year):
        S.ideas, S.ideas_info, S.ideas_domain = None, None, None   # reload the list for the other kind of project
    branch_names = list(BRANCHES.keys())
    default_branch = branch_names.index(student["branch"]) if student.get("branch") in branch_names else 0
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="pm-step">Step 2</div>', unsafe_allow_html=True)
        branch = st.selectbox("Your branch", branch_names, index=default_branch)
    domains = BRANCHES[branch]
    default_domain = domains.index(student["domain"]) if student.get("domain") in domains else 0
    with c2:
        st.markdown('<div class="pm-step">Step 3</div>', unsafe_allow_html=True)
        domain = st.selectbox("Your domain", domains, index=default_domain)

    st.markdown('<div class="pm-step">Search</div>', unsafe_allow_html=True)
    s1, s2 = st.columns([3, 1], vertical_alignment="bottom")
    topic = s1.text_input(f"Search for a project in {domain}", key="idea_topic", max_chars=80,
                          placeholder="Paste a project title (exact match) or type a topic, for example: voltage droop")
    searched = s2.button("Search projects", key="search_ideas", icon=":material/search:")
    topic = (topic or "").strip()
    if searched:
        if topic:
            S.search = {"q": topic, "hits": db.search_ideas(student["id"], topic, domain)}
        else:
            st.warning("Type or paste a project title or topic to search for.")
    if S.get("ideas_domain") != domain or not S.get("ideas"):
        db.adopt_chosen_ideas(student["id"])
        saved = db.saved_ideas(student["id"], domain, category, year)
        S.ideas = agent.sort_hardest_first(saved) if saved else None
        S.ideas_category, S.ideas_domain = (category, year), domain

    kind, budget_choices, budget_default = budgets.budget_options(branch, domain, category)
    c3, c4 = st.columns(2)
    with c3:
        st.markdown('<div class="pm-step">Step 4</div>', unsafe_allow_html=True)
        num_ideas = st.slider("How many ideas do you want?", 3, 20, 10)
    with c4:
        st.markdown('<div class="pm-step">Step 5</div>', unsafe_allow_html=True)
        budget = st.selectbox("Your budget range", budget_choices, index=budget_default, key=f"budget_{kind}")
    c5, c6 = st.columns(2)
    with c5:
        style = st.radio("What kind of ideas do you want?", budgets.STYLES, key="idea_style")
    with c6:
        use_web = st.checkbox("Also search the web (research papers and GitHub) for recent projects", value=True)
        skills = st.text_input("Optional: your skills (for example Python, Arduino, MATLAB)")

    sr = S.get("search")
    if sr:
        sr["hits"] = db.search_ideas(student["id"], sr["q"], domain)      # always fresh, so a chosen project shows as chosen
        st.divider()
        heading(f"Search results for \"{sr['q']}\"")
        hits = sr["hits"]
        if hits:
            exact = len(hits) == 1 and db._norm_title(hits[0][1].get("title")) == db._norm_title(sr["q"])
            st.caption("This is exactly the project you searched for." if exact else
                       f"{len(hits)} saved project(s) match. They come from your saved ideas and chosen projects, not from the AI.")
            chosen_now = {p["plan_key"] for p in db.list_projects(student["id"])}
            for n, (dom_hit, idea_hit) in enumerate(hits[:10], 1):
                b_hit = next((b for b, ds in BRANCHES.items() if dom_hit in ds), branch)
                if idea_hit.get("title") in chosen_now:
                    st.caption("You chose this project. Open it in My projects.")
                idea_card(1000 + n, idea_hit, b_hit, dom_hit or domain, number=n, kp="sr_")
        else:
            st.info("No saved project has this title or topic yet.")
        words = len(sr["q"].split())
        r1, r2, r3 = st.columns(3)
        if words >= 3 and not (hits and db._norm_title(hits[0][1].get("title")) == db._norm_title(sr["q"])):
            if r1.button("Create exactly this project", key="make_exact", type="primary"):
                with st.spinner("Writing the project card for this exact title..."):
                    try:
                        idea_new, mode_new = agent.idea_from_title(branch, domain, sr["q"], skills, budget, category, year)
                        idea_new["budget_choice"] = budget
                        db.save_ideas(student["id"], domain, [idea_new])
                        S.ideas = None
                        st.rerun()
                    except Exception as error:
                        st.error(f"Could not write it: {error}")
        if r2.button("Find NEW ideas about this topic", key="topic_new"):
            if run_ideas(branch, domain, skills, budget, num_ideas, use_web, add_more=True, style=style,
                         category=category, year=year, topic=sr["q"]):
                S.search = {"q": sr["q"], "hits": db.search_ideas(student["id"], sr["q"], domain)}
                st.rerun()
        if r3.button("Clear search", key="clear_search"):
            S.search = None
            st.rerun()
        st.divider()
    if st.button("Suggest new project ideas", type="primary"):
        run_ideas(branch, domain, skills, budget, num_ideas, use_web, style=style, category=category, year=year, topic=topic)

    info = S.ideas_info or {}
    if S.ideas and use_web and info.get("web_used") == "arxiv/github":
        st.caption("Google Search was not available, so I searched arXiv and GitHub instead.")
    elif S.ideas and use_web and info.get("web_used") == "none" and llm.has_key():
        st.info("I could not search the web this time, so these ideas come from the AI's own knowledge."
                + (f" Reason: {info['web_error']}" if info.get("web_error") else ""))
    if S.ideas:
        st.divider()
        heading(f"Your ideas ({len(S.ideas)})" + (f" for \"{topic}\"" if searched and topic else ""))
        counts = {lvl: sum(1 for x in S.ideas if x.get("difficulty") == lvl) for lvl in ("Hard", "Medium", "Easy")}
        level_labels = [f"All ({len(S.ideas)})"] + [f"{lvl} ({counts[lvl]})" for lvl in ("Hard", "Medium", "Easy")]
        shown_level = st.radio("Show", level_labels, horizontal=True, key="idea_level").split(" ")[0]
        st.caption("Every idea you have been shown for this domain stays saved here. A new set is added to the list, never replaces it. "
                   "Ideas you chose are also in My projects.")
        st.caption("Ideas are listed from hardest to easiest. " + (
            "Most are Hard final-year level projects." if category == categories.MAJOR
            else "Most are Easy or Medium, so they are quick to finish."))
        visible = [(i, x) for i, x in enumerate(S.ideas) if shown_level == "All" or x.get("difficulty") == shown_level]
        if not visible:
            st.info(f"No {shown_level} ideas in this list. Choose All, or get a new set of ideas below.")
        st.download_button(f"Download these {len(visible)} ideas only (PDF)",
                           ideapdf.ideas_pdf([x for _, x in visible], student, domain, branch) if visible else b"",
                           file_name=f"{student['roll_no']}_project_ideas.pdf", mime="application/pdf", key="pdf_all",
                           disabled=not visible)
        st.caption("Only want the ideas? Download the PDF and stop here. To build one, press Choose this project to build it: "
                   "you get the study guides, plan and build guide, and at the end " + categories.info(category)["report"] + ".")
        shown_n = S.get("idea_show") or 10
        chosen_titles = {p["plan_key"] for p in db.list_projects(student["id"])}
        for n, (i, idea) in enumerate(visible[:shown_n], 1):
            if idea.get("title") in chosen_titles:
                st.caption("You chose this project. Open it in My projects.")
            idea_card(i, idea, branch, domain, number=n)
        if len(visible) > shown_n:
            st.caption(f"Showing {shown_n} of {len(visible)} ideas.")
            if st.button(f"Show 10 more ideas", key="idea_more"):
                S.idea_show = shown_n + 10
                st.rerun()
        c_more, c_new = st.columns(2)
        if c_more.button(f"Add {min(num_ideas, 6)} more ideas to this list"):
            if run_ideas(branch, domain, skills, budget, min(num_ideas, 6), use_web, add_more=True, style=style,
                         category=category, year=year, topic=topic):
                st.rerun()
        if c_new.button("Get a new set of ideas (your earlier ideas stay saved)", key="refresh_ideas", type="primary"):
            if run_ideas(branch, domain, skills, budget, num_ideas, use_web, refresh=True, style=style,
                         category=category, year=year, topic=topic):
                st.rerun()
        if info.get("sources"):
            with st.expander(f"Web pages used for these ideas ({len(info['sources'])})"):
                for src in info["sources"]:
                    st.markdown(f"- [{src['title']}]({src['url']})")


# ---------------------------------------------------------------------------
# Stage 2: foundation topics
# ---------------------------------------------------------------------------
def load_syllabus():
    """Get the syllabus once per sign-in and keep it in memory."""
    if S.syllabus is None:
        student = S.student
        with st.spinner("Preparing your foundation syllabus..."):
            try:
                S.syllabus, S.syllabus_mode = foundation.get_syllabus(student["branch"], fdomain(student), student.get("idea"))
            except Exception as e:
                st.error(f"Could not prepare the syllabus: {e}")
                st.stop()
    return S.syllabus


def track():
    return foundation.track_key(fdomain(), S.syllabus_mode)


def topics_view():
    student = S.student
    heading("Domain foundations", level=1)
    st.write(f"**Domain:** {student['domain']}  |  **Project:** {student['idea']['title']}")
    with st.container(border=True):
        st.markdown("**Set up your learning environment first**")
        st.write("Before the topics, get your computer, software and hardware ready. The steps are in order, with a test and a fix for every step.")
        if st.button("Open the setup guide", key="topics_setup"):
            go("tools")
    syllabus = load_syllabus()
    if S.syllabus_mode == "demo":
        st.warning("Demo mode: no API key found, so these are sample topics, lessons and tests.")
    status = progress.topic_status(student["id"], track(), syllabus)
    topics_by_id = {t["id"]: t for t in syllabus["topics"]}

    st.write(f"Pass each topic test with **{config.PASS_MARK}% or more** to unlock the next topic.")
    for t in status:
        with st.container(border=True):
            c1, c2 = st.columns([5, 1])
            chip = status_chip(t["passed"], t["unlocked"])
            c1.markdown(f"{chip}\n\n### Topic {t['id']}: {t['title']}", unsafe_allow_html=True)
            why = topics_by_id[t["id"]].get("why_it_matters")
            if why:
                c1.write(why)
            if t["attempts"]:
                c1.caption(f"Best score: {t['best']}%  |  Attempts: {t['attempts']}")
            if t["unlocked"]:
                label = "Review" if t["passed"] else "Open"
                if c2.button(label, key=f"open_{t['id']}"):
                    S.topic_id, S.lesson, S.test, S.result = t["id"], None, None, None
                    go("lesson")
            else:
                pass

    if progress.all_passed(status):
        st.success("You have passed every foundation topic.")
        if st.button("Open my project plan and build guide", type="primary"):
            S.plan = None
            go("plan")

    c1, c2 = st.columns(2)
    if c1.button("Preview my project plan and materials"):
        S.plan = None
        go("plan")
    if c2.button("Choose a different domain or project"):
        go("ideas")


def current_topic():
    return next(t for t in S.syllabus["topics"] if t["id"] == S.topic_id)


def guard_topic():
    """A student can only open a topic that is unlocked."""
    status = progress.topic_status(S.student["id"], track(), load_syllabus())
    if not next(t for t in status if t["id"] == S.topic_id)["unlocked"]:
        go("topics")


def lesson_view():
    load_syllabus()
    guard_topic()
    student, topic = S.student, current_topic()
    if S.lesson is None:
        with st.spinner("Preparing your full study guide (the first time takes about a minute)..."):
            try:
                S.lesson, S.lesson_mode = foundation.get_lesson(student["branch"], fdomain(student), topic)
            except Exception as e:
                st.error(f"Could not prepare the lesson: {e}")
                if st.button("Back to topics"):
                    go("topics")
                st.stop()
    lesson = S.lesson
    heading(f"Topic {topic['id']}: {topic['title']}", level=1)
    if S.get("lesson_mode") == "demo":
        st.caption("Sample study guide (demo mode).")
    st.caption("Take your time. Read each tab, look at the diagrams, try the examples and practice, "
               "then take the test.")
    t_learn, t_diag, t_ex, t_prac, t_video, t_rev = st.tabs(
        ["Learn", "Diagrams", "Worked examples", "Practice and viva", "Videos", "Revision"])
    with t_learn:
        over = lesson["overview"]
        st.markdown(over["what_is_it"])
        if over["why_it_matters"]:
            st.markdown(f"**Why it matters:** {over['why_it_matters']}")
        if over["where_used"]:
            st.markdown("**Where it is used**\n" + "\n".join(f"- {x}" for x in over["where_used"]))
        if over["analogy"]:
            st.info(f"Think of it like this: {over['analogy']}")
        if topic.get("subtopics"):
            st.markdown("**This guide teaches:** " + "; ".join(topic["subtopics"]))
        for i, c in enumerate(lesson["concepts"], start=1):
            with st.container(border=True):
                st.markdown(f"#### {i}. {c['name']}")
                if c.get("covers"):
                    st.caption("Covers: " + "; ".join(c["covers"]))
                st.markdown(c["explanation"])
                if c["analogy"]:
                    st.info(f"Think of it like this: {c['analogy']}")
                if c.get("diagram"):
                    show_diagram(c["diagram"])
                if c["formula"]:
                    st.markdown("**Formula or rule**")
                    st.code(c["formula"], language=None)
                if c["key_points"]:
                    st.markdown("**Remember**\n" + "\n".join(f"- {p}" for p in c["key_points"]))
        if lesson["glossary"]:
            with st.expander("Glossary: important terms"):
                for g in lesson["glossary"]:
                    st.markdown(f"**{g['term']}**: {g['meaning']}")
    with t_diag:
        for d in lesson["diagrams"]:
            with st.container(border=True):
                show_diagram(d)
        if lesson["standard_diagrams"]:
            st.markdown("**More pictures from textbooks** (circuit symbols, waveforms)")
            for query in lesson["standard_diagrams"]:
                links = "  |  ".join(f"[{n}]({u})" for n, u in diagrams.image_links(query))
                st.markdown(f"- {query}: {links}")
    with t_ex:
        for e in lesson["worked_examples"]:
            with st.container(border=True):
                st.markdown(f"#### {e['title']}")
                st.markdown(f"**Problem:** {e['problem']}")
                st.markdown("\n".join(f"{i}. {x}" for i, x in enumerate(e["steps"], start=1)))
                if e["answer"]:
                    st.success(f"Answer: {e['answer']}")
    with t_prac:
        st.markdown("**Practice questions.** Try each one on paper first, then open the answer.")
        for i, p in enumerate(lesson["practice"], start=1):
            with st.expander(f"Question {i}: {p['question']}"):
                st.markdown(p["answer"])
        if lesson["viva"]:
            st.markdown("**Viva questions.** Questions an examiner may ask. Say the answer out loud first.")
            for i, p in enumerate(lesson["viva"], start=1):
                with st.expander(f"Viva {i}: {p['question']}"):
                    st.markdown(p["answer"])
    with t_video:
        video_help(topic["title"], lesson["video_searches"], lesson["standard_diagrams"])
    with t_rev:
        st.markdown("**Quick revision**\n" + "\n".join(f"- {x}" for x in lesson["summary"]))
        if lesson["common_mistakes"]:
            st.markdown("**Common mistakes to avoid**\n" + "\n".join(f"- {x}" for x in lesson["common_mistakes"]))

    c1, c2 = st.columns(2)
    if c1.button("Take the test", type="primary"):
        start_test(topic)
    if c2.button("Back to topics"):
        go("topics")



# ---- exam engine (shared by topic tests and section tests) ------------------
EXAM_CSS = "<style>[data-testid='stSidebar'],[data-testid='stSidebarCollapsedControl'],header{display:none!important}</style>"


def exam_state(token):
    return S.get(f"exam_{token}")


def exam_rules_page(token, title, n_questions, back):
    """Before the exam: the rules, the invigilator code (in lab mode) and the Start button. Questions stay hidden."""
    heading(title, level=1)
    minutes = max(1, round(n_questions * config.EXAM_SECONDS_PER_QUESTION / 60))
    st.subheader("Read the exam rules")
    st.markdown(
        f"- You have **{minutes} minutes** for **{n_questions} questions**. Pass mark: {config.PASS_MARK}%.\n"
        "- Copying, pasting, selecting text, right-click, printing and screenshots are switched off.\n"
        "- The exam opens in full screen. Leaving it, switching tabs or windows hides the questions and counts as a "
        f"violation. After **{config.EXAM_MAX_VIOLATIONS} violations** the exam is submitted automatically.\n"
        "- Your name and roll number are shown faintly on every screen.\n"
        "- Phones and second devices are not allowed. Your invigilator checks this.")
    code_ok = True
    if config.REQUIRE_EXAM_CODE:
        code = st.text_input("Exam code (ask your invigilator)", key=f"code_{token}", max_chars=6)
        code_ok = db.check_exam_code(code)
        if code and not code_ok:
            st.error("That code is wrong or has expired. Ask your invigilator for a new one.")
    c1, c2 = st.columns(2)
    if c1.button("Start the exam", type="primary", disabled=not code_ok, key=f"start_{token}"):
        S[f"exam_{token}"] = {"deadline": time.time() + n_questions * config.EXAM_SECONDS_PER_QUESTION,
                              "violations": 0, "seq": 0, "supervised": config.REQUIRE_EXAM_CODE}
        st.rerun()
    if c2.button("Back", key=f"back_{token}"):
        back()


def run_exam(token, title, questions, key_prefix, finish):
    """Show the guarded exam. Calls finish(answers, violations, supervised, auto_submitted) when it ends."""
    ex = exam_state(token)
    st.markdown(EXAM_CSS, unsafe_allow_html=True)
    heading(title, level=1)
    left = ex["deadline"] - time.time()
    ev = examguard.guard(S.student["name"], S.student["roll_no"], token, max(0, left), ex["violations"],
                         config.EXAM_MAX_VIOLATIONS, config.EXAM_REQUIRE_FULLSCREEN)
    auto = False
    if ev and ev.get("seq", 0) > ex["seq"]:
        ex["seq"] = ev["seq"]
        ex["violations"] = max(ex["violations"], int(ev.get("violations", 0)))
    if ex["violations"] >= config.EXAM_MAX_VIOLATIONS or left <= 0 or (ev and ev.get("type") == "timeout"):
        auto = True
    chosen = []
    for i, q in enumerate(questions):
        chosen.append(st.radio(question_label(i, q), q["options"], index=None, key=f"{key_prefix}_{token}_{i}"))
    submitted = st.button("Submit answers", type="primary", key=f"submit_{token}")
    if submitted or auto:
        answers = [q["options"].index(c) if c is not None else None for q, c in zip(questions, chosen)]
        finish(answers, ex["violations"], ex["supervised"], auto)


def start_test(topic):
    student = S.student
    with st.spinner("Writing your test..."):
        try:
            questions, _ = foundation.make_test(student["branch"], fdomain(student), topic, S.lesson)
        except Exception as e:
            st.error(f"Could not write the test: {e}")
            st.stop()
    S.test = {"questions": questions, "token": uuid.uuid4().hex[:8]}
    go("test")


def test_view():
    load_syllabus()
    guard_topic()
    topic, test = current_topic(), S.test
    if not test:
        go("lesson")
    questions, token = test["questions"], test["token"]
    title = f"Test: Topic {topic['id']}, {topic['title']}"
    if not exam_state(token):
        exam_rules_page(token, title, len(questions), lambda: go("lesson"))
        return

    def finish(answers, violations, supervised, auto):
        result = grading.grade(questions, answers)
        attempt_id = db.save_attempt(S.student["id"], track(), topic["id"], questions, answers, result["score"],
                                     result["passed"], violations, supervised, auto)
        S.result = dict(result, violations=violations, auto_submitted=auto, questions=questions, attempt_id=attempt_id)
        S.pop(f"exam_{token}", None)
        go("result")

    run_exam(token, title, questions, "q", finish)



REPORT_REASONS = ["The answer marked correct is wrong", "More than one option is correct",
                  "The question is unclear or has a mistake", "The question is not about this topic"]


def report_box(w, result, track_name, topic_id, kp):
    """Under a missed question: let the student report it as faulty."""
    questions = result.get("questions") or []
    if not (0 < w["number"] <= len(questions)):
        return
    key = f"rep_{kp}_{w['number']}"
    with st.expander("Report a problem with this question"):
        reason = st.selectbox("What is wrong?", REPORT_REASONS, key=key + "_r")
        detail = st.text_input("Anything to add? (optional)", key=key + "_d", max_chars=200)
        if st.button("Send report", key=key + "_b"):
            db.add_report(S.student["id"], result.get("attempt_id"), track_name, topic_id,
                          questions[w["number"] - 1], reason, detail)
            st.success("Thank you. Your guide will check it. If it is accepted, your mark is corrected.")


def result_view():
    load_syllabus()
    topic, result = current_topic(), S.result
    if not result:
        go("topics")
    heading(f"Result: Topic {topic['id']}", level=1)
    if result.get("auto_submitted"):
        st.warning("This exam was submitted automatically (time ran out or too many rule violations).")
    if result.get("violations"):
        st.caption(f"Rule violations recorded: {result['violations']}")
    st.metric("Your score", f"{result['score']}%", f"{result['correct']} of {result['total']} correct")
    if result["passed"]:
        st.success(f"You passed (pass mark {config.PASS_MARK}%). The next topic is now unlocked.")
    else:
        st.error(f"Not passed yet (pass mark {config.PASS_MARK}%). Read the explanations below, then retake the test.")
    if result["wrong"]:
        st.subheader("Review the questions you missed")
        if result["weak_tags"]:
            st.write("Weak areas: " + ", ".join(result["weak_tags"]))
        for w in result["wrong"]:
            with st.container(border=True):
                if w.get("diagram"):
                    st.graphviz_chart(diagrams.dot_for_diagram(w["diagram"]))
                st.markdown(f"**Question {w['number']}. {w['question']}**")
                st.write(f"Your answer: {w['your_answer']}")
                st.write(f"Correct answer: {w['correct_answer']}")
                if w["explanation"]:
                    st.info(w["explanation"])
                report_box(w, result, track(), topic["id"], "t")
    c1, c2 = st.columns(2)
    if result["passed"]:
        if c1.button("Back to the topic list", type="primary"):
            go("topics")
    else:
        if c1.button("Retake with new questions", type="primary"):
            start_test(topic)
        if c2.button("Read the lesson again"):
            go("lesson")


# ---------------------------------------------------------------------------
# Stage 3: project plan and step-by-step build guide
# ---------------------------------------------------------------------------
def foundations_done():
    """Building opens only after every foundation topic is passed. Never calls the AI."""
    syllabus = saved_syllabus()
    if not syllabus:
        return False
    mode = S.syllabus_mode or "saved"
    status = progress.topic_status(S.student["id"], foundation.track_key(fdomain(), mode), syllabus)
    return progress.all_passed(status)


def load_plan():
    if S.plan is None:
        with st.spinner("Writing your project plan (this can take a minute)..."):
            try:
                S.plan, S.plan_mode, S.chosen_title = buildguide.get_plan(S.student, S.student["idea"])
            except Exception as e:
                st.error(f"Could not write the project plan: {e}")
                if st.button("Back to topics"):
                    go("topics")
                st.stop()
    return S.plan


def build_track():
    return buildguide.build_track(S.student["idea"], S.plan_mode)


def section_status():
    return progress.topic_status(S.student["id"], build_track(), {"topics": S.plan["sections"]})


def plan_view():
    student = S.student
    if not student.get("idea"):
        go("ideas")
    ready = foundations_done()
    plan = load_plan()
    heading("Your project plan", level=1)
    st.caption(categories.tag_line(student["idea"]) + f"  |  {categories.info(student['idea'])['when']}")
    if not ready:
        st.info("This is a preview, so you can see what the project needs before you start. "
                "Pass every foundation topic to unlock the build sections.")
    if S.plan_mode == "demo":
        st.warning("Demo mode: no API key found, so this is a sample plan.")

    st.subheader("1. Choose your project title")
    options = plan["title_options"]
    index = options.index(S.chosen_title) if S.chosen_title in options else 0
    title = st.radio("Pick one of these three titles", options, index=index, key="title_choice")
    if title != S.chosen_title:
        S.chosen_title = title
        if S.plan_mode != "demo":
            db.set_chosen_title(student["id"], buildguide.plan_key(student["idea"]), title)

    st.subheader("2. What you will build")
    st.write(plan["summary"])
    if plan["how_it_works"]:
        st.write(plan["how_it_works"])

    st.subheader("3. What you need (materials and tools)")
    rows = parts.parts_list(plan)
    if S.plan_mode != "demo" and config.LIVE_PRICES:
        with st.spinner("Checking today's prices in the shops..."):
            rows = _live_rows(plan)
    team = db.get_team(student.get("team_id"))
    members = len(team["members"]) if team else 1
    table = []
    for r in rows:
        line = {"Item": r["item"], "Qty": r["qty"], "Price each": "Free" if r["free"] else parts.money_range(r["unit_low"], r["unit_high"]),
                "Price from": "Free" if r["free"] else ("Shop price: " + "; ".join(f"{p['title'][:40]} ({p['shop']})" for p in r["live"])
                                                        if r["live"] else "Estimate (not found in shops)"),
                "Used for": r["purpose"], "Where": r["where"], "Cheaper option": r["alternative"]}
        for name, _ in parts.STORES:
            line[name] = r["links"].get(name)
        table.append(line)
    cfg = {name: st.column_config.LinkColumn(name, display_text="Search") for name, _ in parts.STORES}
    st.dataframe(table, hide_index=True, column_config=cfg)
    total = parts.totals(rows)
    c1, c2 = st.columns(2)
    c1.metric("Estimated parts cost", parts.money_range(total["low"], total["high"]))
    if members > 1:
        share = parts.per_member(total, members)
        c2.metric(f"Per team member ({members})", parts.money_range(share["low"], share["high"]))
    live_n = sum(1 for r in rows if r["live"])
    st.caption(f"{live_n} of {sum(1 for r in rows if not r['free'])} parts were priced from the shops today "
               f"({time.strftime('%d %b %Y')}). The rest are estimates. Prices include only what the shop shows, so add delivery.")
    warning = parts.over_budget(total, student.get("idea")) or parts.check_budget(total, student.get("idea"))
    if warning:
        st.warning(warning)
    st.caption("Prices are per item. The Search links open each shop's own search page for the part, so you can "
               "compare real prices before you buy. Shop prices change often.")
    with st.expander("How to keep the cost low"):
        st.markdown("\n".join(f"- {t}" for t in parts.BUY_TIPS))
    st.download_button("Download the parts list (Excel)", parts.xlsx_bytes(rows, S.chosen_title or student["idea"]["title"], members),
                       file_name=f"{student['roll_no']}_parts_list.xlsx", key="dl_parts",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if plan["software_tools"]:
        st.markdown("**Software and tools**")
        st.caption("Open an item for the download link and the install steps.")
        _plan_software(plan["software_tools"])

    if plan.get("tools_needed") or plan.get("total_time"):
        c1, c2 = st.columns(2)
        if plan.get("total_time"):
            c1.metric("Estimated time for the whole build", plan["total_time"])
        if plan.get("tools_needed"):
            c2.markdown("**Workshop tools you will need**\n" + "\n".join(f"- {t}" for t in plan["tools_needed"]))

    st.subheader("4. Diagrams")
    st.markdown("**Block diagram: the whole project**")
    st.graphviz_chart(buildguide.diagram_dot(plan))
    if not plan.get("extra_diagrams") and S.plan_mode != "demo" and not S.extra_tried:
        S.extra_tried = True          # try once per visit, so a failure does not repeat on every click
        with st.spinner("Drawing more diagrams for your project..."):
            try:
                S.plan = plan = buildguide.add_extra_diagrams(student, student["idea"], plan)
            except Exception:
                pass            # the plan works without them; they are tried again next time
    for d in plan.get("extra_diagrams") or []:
        with st.container(border=True):
            show_diagram(d)
    with st.container(border=True):
        show_diagram(buildguide.roadmap(plan))

    st.subheader("5. What you should get at the end")
    st.write(plan["expected_output"]["description"])
    if plan["expected_output"]["how_to_verify"]:
        st.markdown("**How to check it is correct**\n" +
                    "\n".join(f"- {v}" for v in plan["expected_output"]["how_to_verify"]))

    if plan["safety_notes"]:
        st.warning("**Safety and care**\n\n" + "\n".join(f"- {n}" for n in plan["safety_notes"]))

    st.subheader("6. Build it, one section at a time")
    st.write(f"Finish each section, record your output, and pass its test ({config.PASS_MARK}% or more) "
             "to unlock the next section.")
    for sec in section_status():
        sec["unlocked"] = sec["unlocked"] and ready
        info = next(x for x in plan["sections"] if x["id"] == sec["id"])
        with st.container(border=True):
            c1, c2 = st.columns([5, 1])
            chip = status_chip(sec["passed"], sec["unlocked"])
            c1.markdown(f"{chip}\n\n### Section {sec['id']}: {sec['title']}", unsafe_allow_html=True)
            if info["goal"]:
                c1.write(f"**You will have:** {info['goal']}")
            if sec["attempts"]:
                c1.caption(f"Best test score: {sec['best']}%  |  Attempts: {sec['attempts']}")
            if sec["unlocked"]:
                if c2.button("Review" if sec["passed"] else "Open", key=f"sec_{sec['id']}"):
                    S.section_id, S.section_guide, S.section_test, S.section_result = sec["id"], None, None, None
                    S.help_answer = None
                    go("section")
            else:
                pass


    build_downloads(plan, ready)
    if plan["upgrade_ideas"]:
        with st.expander("Ideas to make your project stand out"):
            st.markdown("\n".join(f"- {u}" for u in plan["upgrade_ideas"]))
    if ready and all(s["passed"] for s in section_status()):
        st.success("You have built and passed every section. Next: " + categories.info(S.student["idea"])["report"] + ".")
        if st.button("Write my paper and book", type="primary", key="to_final"):
            go("final")
    if st.button("Back to the foundation topics" if not ready else "Back to home"):
        go("topics" if not ready else "home")


def build_downloads(plan, ready):
    """Download the code and the build manual for every section the student has unlocked so far."""
    st.subheader("7. Download the code and the build manual")
    if not ready:
        st.caption("Pass the foundation topics to unlock the build sections. Then the code and manual for each unlocked "
                   "section can be downloaded here.")
        return
    student = S.student
    unlocked = {s["id"] for s in section_status() if s["unlocked"]}
    st.write("Get everything for the sections you have unlocked: the complete code files in a ZIP, and a Word manual with "
             "the wiring, steps, code, tests and fixes. New sections are added as you pass each test.")
    guides = {k: v for k, v in projectcode.load_guides(student, student["idea"], plan).items() if k in unlocked}
    todo = [s for s in projectcode.missing_sections(plan, guides) if s["id"] in unlocked]
    if todo and st.button(f"Write the guide and code for {len(todo)} unlocked section(s)", key="write_all_sections"):
        bar = st.progress(0.0, text="Writing...")
        failed = projectcode.write_missing(
            student, student["idea"], plan, S.chosen_title, S.plan_mode,
            progress=lambda n, total, sec: bar.progress(n / total, text=f"Written section {sec['id']} ({n} of {total})"),
            only_ids=unlocked)
        bar.empty()
        for sec, error in failed:
            st.error(f"Section {sec['id']} could not be written: {error}. Try again in a minute.")
        st.rerun() if not failed else None
    title = S.chosen_title or student["idea"]["title"]
    roll = student["roll_no"].replace("/", "-")
    if any(guides.get(s["id"]) for s in plan["sections"]):
        c1, c2 = st.columns(2)
        zipped = projectcode.code_bundle(student, student["idea"], plan, guides, title)
        if zipped:
            c1.download_button("Download the project code (ZIP)", zipped, file_name=f"{roll}_project_code.zip",
                               mime="application/zip", key="dl_code_zip")
        else:
            c1.caption("No code files yet. This project has no code in the sections written so far.")
        c2.download_button("Download the build manual (Word)", projectcode.manual_docx(student, student["idea"], plan, guides, title),
                           file_name=f"{roll}_build_manual.docx", mime=DOCX_MIME, key="dl_manual")
        st.caption("The code is written by the AI mentor and has not been run by the app. Run each section, fix any error "
                   "with the guide, and test it yourself.")
    else:
        st.info("Open a section, or press the button above, to write its guide and code first.")


def current_section():
    return next(x for x in S.plan["sections"] if x["id"] == S.section_id)


def guard_section():
    if not foundations_done():
        go("topics")
    load_plan()
    status = section_status()
    if not next(x for x in status if x["id"] == S.section_id)["unlocked"]:
        go("plan")


def load_section_guide(section):
    if S.section_guide is None:
        with st.spinner("Writing the guide for this section..."):
            try:
                S.section_guide, _ = buildguide.get_section(
                    S.student, S.student["idea"], S.plan, section, S.chosen_title, S.plan_mode)
            except Exception as e:
                st.error(f"Could not write the section guide: {e}")
                if st.button("Back to the plan"):
                    go("plan")
                st.stop()
    return S.section_guide


def _install_first(section, guide):
    """What to install before this section: the guide's own steps, plus the official steps for tools it mentions."""
    import toolguide
    own = guide.get("install") or []
    text = " ".join([" ".join(guide.get("prepare") or []), " ".join(guide.get("setup_commands") or []),
                     " ".join(guide.get("you_need") or []), " ".join(f["filename"] for f in guide.get("files") or []),
                     " ".join(i["name"] for i in own)])
    named = " ".join(i["name"].lower() for i in own)
    extra = [i for i in toolguide.match(text, limit=6) if toolguide.TOOLS[i]["name"].lower().split(" (")[0] not in named][:4]
    import hardware_guide as hw
    hw_ids = hw.match(text + " " + str(section.get("title", "")) + " " + str(section.get("goal", "")), limit=3)
    if hw_ids:
        st.subheader("Set up your hardware first")
        st.caption("Skip any part you already tested. Do the short test before you write the project code.")
        _hw_cards(hw_ids, f"sec{section['id']}")
    if not own and not extra:
        return
    st.subheader("Install these first")
    st.caption("Skip any you already have. Run the check after each install. If the check fails, read the fix, then ask the mentor below.")
    for k, t in enumerate(own):
        with st.expander(f"{t['name']}" + (f": {t['why']}" if t.get("why") else ""), expanded=section["id"] == 1 and k < 2):
            for n, step in enumerate(t["steps"], 1):
                st.write(f"{n}. {step}")
            if t.get("check"):
                st.markdown("**Check it worked**")
                st.code(t["check"], language="bash")
                if t.get("expected"):
                    st.success(f"You should see: {t['expected']}")
            if t.get("if_fails"):
                st.warning(f"If it fails: {t['if_fails']}")
            ids = toolguide.match(t["name"], limit=1)
            if ids:
                st.link_button("Open the official download page", toolguide.TOOLS[ids[0]]["url"],
                               key=f"inst_{section['id']}_{k}_{ids[0]}")
    for i in extra:
        t = toolguide.TOOLS[i]
        with st.expander(f"{t['name']}: {t['what']}"):
            for n, step in enumerate(t["steps"], 1):
                st.write(f"{n}. {step}")
            st.link_button("Open the official page", t["url"], key=f"instx_{section['id']}_{i}")


def section_view():
    guard_section()
    student, section = S.student, current_section()
    guide = load_section_guide(section)
    key = buildguide.plan_key(student["idea"])
    log = db.load_build_log(student["id"], key, section["id"])

    heading(f"Section {section['id']}: {section['title']}", level=1)
    st.write(f"**You will have:** {section['goal']}")
    if guide.get("time_needed"):
        st.caption(f"Time needed: {guide['time_needed']}")
    if guide["why"]:
        st.write(guide["why"])
    if guide.get("prepare"):
        st.markdown("**Get ready first**\n" + "\n".join(f"- {x}" for x in guide["prepare"]))
    if guide["you_need"]:
        st.markdown("**You need**\n" + "\n".join(f"- {x}" for x in guide["you_need"]))

    _install_first(section, guide)

    if guide["learn_first"]:
        st.subheader("Learn this first")
        for c in guide["learn_first"]:
            st.markdown(f"**{c['concept']}**  \n{c['explain']}")

    if guide.get("diagram"):
        st.subheader("What you are building")
        show_diagram(guide["diagram"])

    if guide["before_power_on"]:
        st.warning("**Before you switch on power, check:**\n\n" +
                   "\n".join(f"- {x}" for x in guide["before_power_on"]) +
                   "\n\nAlso check your own board's pinout or datasheet. Parts differ.")

    if guide.get("connections"):
        st.subheader("Connections to make")
        st.dataframe([{"From": c["from"], "To": c["to"], "Note": c["note"]} for c in guide["connections"]],
                     hide_index=True)
        st.caption("Check every pin against your own board's pinout before you connect anything.")

    st.subheader("Steps")
    for i, step in enumerate(guide["steps"], start=1):
        with st.container(border=True):
            st.markdown(f"**Step {i}.** {step['do']}")
            if step.get("where"):
                st.caption(f"Where: {step['where']}")
            if step.get("command"):
                st.code(step["command"], language="bash")
            if step.get("details"):
                st.markdown(step["details"])
            if step.get("expect"):
                st.success(f"You should see: {step['expect']}")
            if step.get("screenshot"):
                st.info(f"Take a screenshot here: {step['screenshot']}. Upload it in the evidence check-in below. "
                        "It goes into your project book.")
            if step["why"]:
                st.caption(f"Why: {step['why']}")
    if guide.get("assembly_tips"):
        st.subheader("Assembly tips")
        st.markdown("\n".join(f"- {x}" for x in guide["assembly_tips"]))
    if guide.get("setup_commands"):
        st.subheader("Set up")
        st.code("\n".join(guide["setup_commands"]), language="bash")
    files = guide.get("files") or []
    if files:
        st.subheader(f"Code for this section ({len(files)} file{'s' if len(files) != 1 else ''})")
        st.caption("Copy each file exactly as it is, into the file name shown. Read the explanation, then run it. "
                   "The code is written by the AI and not run by the app, so test it and fix any error with the guide.")
        for f in files:
            with st.expander(f"{f['filename']}: {f['purpose']}", expanded=len(files) == 1):
                st.code(f["code"], language=None if f["language"] in ("", "text", "none") else f["language"])
                st.download_button("Download this file", f["code"], file_name=f["filename"].split("/")[-1], key=f"dl_{section['id']}_{f['filename']}")
                if f["explained"]:
                    st.markdown("**What it does, part by part**")
                    for part in f["explained"]:
                        st.markdown(f"`{part['part']}`  \n{part['meaning']}")
    elif guide.get("code"):
        st.markdown("**Example code**")
        st.code(guide["code"], language=None if guide["code_language"] in ("", "none") else guide["code_language"])
    run = guide.get("run") or {}
    if run.get("command"):
        st.subheader("Run it")
        st.code(run["command"], language="bash")
        if run.get("expected_output"):
            st.success(f"You should see: {run['expected_output']}")
    if guide.get("measurements"):
        st.subheader("Measurements to take")
        st.dataframe([{"Measure": m["what"], "How": m["how"], "Expected": m["expected"]} for m in guide["measurements"]],
                     hide_index=True)

    if guide.get("test_procedure"):
        st.subheader("Test it")
        st.markdown("\n".join(f"{i}. {x}" for i, x in enumerate(guide["test_procedure"], start=1)))

    st.subheader("Check your output")
    st.write("When this section works, you should see:")
    with st.form(f"log_{section['id']}"):
        ticks = [st.checkbox(c, value=log["confirmed"], key=f"tick_{section['id']}_{i}")
                 for i, c in enumerate(guide["check_output"])]
        note = st.text_area("Write what you saw or measured (for example a reading, a value, what happened). "
                            "This goes into your project book.", value=log["note"])
        saved = st.form_submit_button("Save my output", type="primary")
    if saved:
        confirmed = all(ticks) and len(note.strip()) >= 5
        db.save_build_log(student["id"], key, section["id"], note.strip(), confirmed)
        if confirmed:
            st.success("Saved. You can now take the section test.")
            log = {"note": note.strip(), "confirmed": True}
        else:
            st.error("Tick every check and write a short note about what you saw. If something does not "
                     "match, use the help box below.")

    evidence_block(student, key, section, guide)

    if guide["if_stuck"]:
        with st.expander("Common problems and fixes"):
            for item in guide["if_stuck"]:
                st.markdown(f"**{item['problem']}**  \n{item['fix']}")
    if guide.get("recap"):
        with st.expander("Quick recap of this section"):
            st.markdown("\n".join(f"- {x}" for x in guide["recap"]))

    with st.expander("Videos and pictures to help with this section"):
        video_help(section["title"] + " " + S.student["idea"]["title"], guide.get("video_searches", []),
                   [section["title"] + " diagram"])

    st.subheader("I'm stuck")
    question = st.text_area("Tell me what you did and what happened (include any error message)", key="help_q")
    if st.button("Ask the mentor"):
        if len(question.strip()) < 5:
            st.error("Please describe your problem first.")
        else:
            with st.spinner("Thinking..."):
                try:
                    S.help_answer = buildguide.ask_help(student, student["idea"], S.plan, section,
                                                        guide, question, S.chosen_title)
                except Exception as e:
                    S.help_answer = None
                    st.error(f"Could not get help: {e}")
    if S.help_answer:
        st.info(S.help_answer)

    st.divider()
    c1, c2 = st.columns(2)
    if log["confirmed"] and evidence_done(student, key, section):
        if c1.button("Take the section test", type="primary"):
            start_section_test(section)
    elif log["confirmed"]:
        c1.caption("Finish the evidence check-in (a picture and three answers) to unlock the section test.")
    else:
        c1.caption("Save your output (all checks ticked) to unlock the section test.")
    if c2.button("Back to the plan"):
        go("plan")



def evidence_done(student, key, section):
    if not config.REQUIRE_EVIDENCE:
        return True
    ev = db.load_evidence(student["id"], key, section["id"])
    return bool(ev and ev["complete"])


def evidence_block(student, key, section, guide):
    """Evidence check-in: a picture of the result, then three questions only the builder could answer."""
    st.subheader("Evidence check-in")
    st.write("Upload a clear photo or screenshot of your result for this section, then answer three short questions in your "
             "own words. This shows you built it yourself. It does not replace the section test.")
    st.info("Your picture is also placed in your project book and paper as a figure (Implementation and Results chapters), "
            "with your one-line description as its caption. Choose a clear screenshot of the real output, and keep personal "
            "details like passwords or keys out of it.")
    ev = db.load_evidence(student["id"], key, section["id"])
    up = st.file_uploader("Photo or screenshot (PNG, JPG or WEBP)", type=["png", "jpg", "jpeg", "webp"],
                          key=f"ev_file_{section['id']}")
    note = st.text_input("What does the picture show? (one line)", value=(ev or {}).get("note") or "",
                         key=f"ev_note_{section['id']}", max_chars=200)
    if st.button("Submit picture", key=f"ev_go_{section['id']}"):
        if up is None:
            st.error("Please choose a picture first.")
        else:
            raw = up.getvalue()
            mime, error = evidence.check_upload(raw)
            if error:
                st.error(error)
            else:
                with st.spinner("Looking at your picture..."):
                    review, used_ai = evidence.review(section, guide, (mime, raw), note)
                db.save_evidence(student["id"], key, section["id"], up.name, mime, raw, note, review, [], False)
                st.rerun()
    ev = db.load_evidence(student["id"], key, section["id"])
    if not ev or not ev["data"]:
        return
    st.image(ev["data"], width=320)
    review = ev["review"]
    if review.get("seen"):
        verdict = {"yes": "looks right", "partly": "looks partly right", "unclear": "is unclear"}[review["looks_right"]]
        st.caption(f"The mentor says your picture {verdict}: {review['seen']}")
        if review.get("missing"):
            st.caption("Not visible yet: " + "; ".join(review["missing"]))
    answers = list(ev["answers"]) + [""] * 3
    with st.form(f"ev_form_{section['id']}"):
        typed = [st.text_area(f"{i + 1}. {q}", value=answers[i], key=f"ev_a_{section['id']}_{i}", height=80)
                 for i, q in enumerate(review.get("questions", [])[:3])]
        saved = st.form_submit_button("Save my answers", type="primary")
    if saved:
        done = evidence.is_complete(True, typed)
        db.save_evidence(student["id"], key, section["id"], ev["filename"], ev["mime"], ev["data"], ev["note"],
                         review, typed, done)
        if done:
            st.success("Evidence check-in complete.")
        else:
            st.error(f"Please answer all three questions with at least {evidence.MIN_ANSWER_CHARS} characters each.")
    elif ev["complete"]:
        st.success("Evidence check-in complete.")


def start_section_test(section):
    with st.spinner("Writing your test..."):
        try:
            questions, _ = buildguide.make_section_test(
                S.student, S.student["idea"], S.plan, section, S.section_guide, S.chosen_title)
        except Exception as e:
            st.error(f"Could not write the test: {e}")
            st.stop()
    S.section_test = {"questions": questions, "token": uuid.uuid4().hex[:8]}
    go("stest")


def section_test_view():
    guard_section()
    section, test = current_section(), S.section_test
    if not test:
        go("section")
    questions, token = test["questions"], test["token"]
    title = f"Test: Section {section['id']}, {section['title']}"
    if not exam_state(token):
        exam_rules_page(token, title, len(questions), lambda: go("section"))
        return

    def finish(answers, violations, supervised, auto):
        result = grading.grade(questions, answers)
        attempt_id = db.save_attempt(S.student["id"], build_track(), section["id"], questions, answers,
                                     result["score"], result["passed"], violations, supervised, auto)
        S.section_result = dict(result, violations=violations, auto_submitted=auto, questions=questions,
                                attempt_id=attempt_id)
        S.pop(f"exam_{token}", None)
        go("sresult")

    run_exam(token, title, questions, "sq", finish)


def section_result_view():
    guard_section()
    section, result = current_section(), S.section_result
    if not result:
        go("plan")
    heading(f"Result: Section {section['id']}", level=1)
    if result.get("auto_submitted"):
        st.warning("This exam was submitted automatically (time ran out or too many rule violations).")
    if result.get("violations"):
        st.caption(f"Rule violations recorded: {result['violations']}")
    st.metric("Your score", f"{result['score']}%", f"{result['correct']} of {result['total']} correct")
    if result["passed"]:
        st.success(f"You passed (pass mark {config.PASS_MARK}%). The next section is now unlocked.")
    else:
        st.error(f"Not passed yet (pass mark {config.PASS_MARK}%). Read the explanations, then retake the test.")
    if result["wrong"]:
        st.subheader("Review the questions you missed")
        if result["weak_tags"]:
            st.write("Weak areas: " + ", ".join(result["weak_tags"]))
        for w in result["wrong"]:
            with st.container(border=True):
                if w.get("diagram"):
                    st.graphviz_chart(diagrams.dot_for_diagram(w["diagram"]))
                st.markdown(f"**Question {w['number']}. {w['question']}**")
                st.write(f"Your answer: {w['your_answer']}")
                st.write(f"Correct answer: {w['correct_answer']}")
                if w["explanation"]:
                    st.info(w["explanation"])
                report_box(w, result, build_track(), section["id"], "s")
    c1, c2 = st.columns(2)
    if result["passed"]:
        if c1.button("Back to the plan", type="primary"):
            go("plan")
    else:
        if c1.button("Retake with new questions", type="primary"):
            start_section_test(section)
        if c2.button("Read the section again"):
            go("section")



# ---------------------------------------------------------------------------
# Stage 4 and 5: IEEE paper and project book
# ---------------------------------------------------------------------------
def final_facts():
    """The plan, the student's saved notes, and the text block the AI is given. Returns None if not ready."""
    load_plan()
    plan, idea = S.plan, S.student["idea"]
    key = buildguide.plan_key(idea)
    notes = {s["id"]: db.load_build_log(S.student["id"], key, s["id"])["note"] for s in plan["sections"]}
    evid = _evidence_for_docs(key)
    scores = db.best_scores(S.student["id"], build_track())
    brief, bp = _brief_docs(S.student["id"], key)
    facts = reports.project_facts(S.student, idea, plan, S.chosen_title, notes, evid, scores, brief, (bp or {}).get("papers"))
    return plan, key, facts


def download_name(kind):
    roll = S.student["roll_no"].replace("/", "-")
    return f"{roll}_{kind}.docx"


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def final_view():
    idea = S.student.get("idea")
    minor = bool(idea) and categories.of(idea) == categories.MINOR
    heading("Paper and project report" if minor else "Paper and project book", level=1)
    if not idea:
        go("ideas")
    plan = load_plan()
    status = section_status()
    if not progress.all_passed(status):
        st.info("Finish and pass every build section first. Your paper and book are written from what you really built.")
        if st.button("Back to the plan"):
            go("plan")
        return
    key = buildguide.plan_key(idea)
    title = S.chosen_title or idea["title"]
    tab_details, tab_paper, tab_book = st.tabs(["1. Your details", "2. IEEE paper",
                                                "3. Project report" if minor else "3. Project book"])

    saved = db.load_document(S.student["id"], "details", "") or {}
    details = dict(reports.DEFAULT_DETAILS, **saved)

    with tab_details:
        st.write("These go on the title page, certificate and acknowledgement of your book. You can change them any time.")
        with st.form("details_form"):
            values = {}
            for field, label in reports.DETAIL_FIELDS:
                if field == "team_members":
                    team_ = db.get_team(S.student.get("team_id"))
                    roster = "\n".join(f"{m['name']} - {m['roll_no']}" for m in team_["members"]) if team_ else ""
                    default = details[field] or roster or f"{S.student['name']} - {S.student['roll_no']}"
                    values[field] = st.text_area(label, value=default, height=110)
                else:
                    values[field] = st.text_input(label, value=details[field])
            c1, c2, c3 = st.columns(3)
            values["font"] = c1.selectbox("Font", reports.FONTS, index=reports.FONTS.index(details["font"])
                                          if details["font"] in reports.FONTS else 0)
            values["font_size"] = c2.number_input("Font size", 10, 14, int(details["font_size"]))
            values["line_spacing"] = c3.selectbox("Line spacing", [1.0, 1.15, 1.5, 2.0],
                                                  index=[1.0, 1.15, 1.5, 2.0].index(float(details["line_spacing"]))
                                                  if float(details["line_spacing"]) in (1.0, 1.15, 1.5, 2.0) else 2)
            if st.form_submit_button("Save details", type="primary"):
                db.save_document(S.student["id"], "details", "", values)
                st.success("Saved.")
                details = dict(details, **values)
        st.caption("Page margins follow the JNTUA style (left 1.5 inch, others 1 inch). Check your college's latest "
                   "format notice and tell your guide if anything differs.")

    with tab_paper:
        paper = db.load_document(S.student["id"], "paper", key) or S.get("paper_demo")
        st.write("A short conference-style paper (about 4 to 6 pages, two columns) written from your project and your notes.")
        label = "Write again" if paper else "Write my paper draft"
        if st.button(label, type="primary", key="write_paper"):
            plan_, _, facts = final_facts()
            with st.spinner("Writing your paper (about a minute)..."):
                try:
                    paper, is_demo = reports.write_paper(facts, title)
                except Exception as e:
                    st.error(f"Could not write the paper: {e}")
                    st.stop()
            if is_demo:
                S.paper_demo = paper
            else:
                db.save_document(S.student["id"], "paper", key, paper)
            st.rerun()
        if paper:
            _document_preview(paper, "paper", details, key, title)

    with tab_book:
        book = db.load_document(S.student["id"], "book", key) or S.get("book_demo")
        if minor:
            st.write("The mini project report, about 30 to 35 pages: title page, certificate, declaration, acknowledgement, "
                     "abstract, contents, chapters, references and appendices, in JNTUA style. Writing it takes a few minutes.")
        else:
            st.write("The full project book, about 50 to 60 pages: title page, certificate, declaration, acknowledgement, "
                     "abstract, contents, seven chapters, references and appendices, in JNTUA style. Writing it takes several minutes.")
        label = "Write again" if book else ("Write my project report" if minor else "Write my project book")
        partial = db.load_document(S.student["id"], "book_partial", key)
        if partial and not book:
            st.info("A part of your book was written earlier. Press the button to continue from where it stopped.")
            label = "Continue writing my book"
        if st.button(label, type="primary", key="write_book"):
            plan_, _, facts = final_facts()
            bar = st.progress(0.0, text="Starting... a full book takes several minutes. Keep this page open.")
            try:
                book, is_demo = reports.write_book(
                    facts, title, plan_, progress=lambda f, t: bar.progress(min(f, 1.0), text=t),
                    resume=None if book else partial,
                    checkpoint=lambda b: db.save_document(S.student["id"], "book_partial", key, b))
            except Exception as e:
                st.error(f"Stopped before the end: {e}  Your finished chapters are saved. Press the button again to continue.")
                st.stop()
            if is_demo:
                S.book_demo = book
            else:
                db.save_document(S.student["id"], "book", key, book)
                db.save_document(S.student["id"], "book_partial", key, {"partial": False, "abstract": "", "chapters": []})
            st.rerun()
        if book:
            _document_preview(book, "book", details, key, title)
    if st.button("Back to home"):
        go("home")


def _evidence_for_docs(key):
    """{section id: evidence row with the picture} for the sections the student has proved."""
    found = {}
    for s in S.plan["sections"]:
        ev = db.load_evidence(S.student["id"], key, s["id"])
        if ev and ev.get("data"):
            found[s["id"]] = ev
    return found


def _observed_for_docs(key):
    """{section id: {note, score}}: what the student wrote after each section and the section test score."""
    scores = db.best_scores(S.student["id"], build_track())
    return {s["id"]: {"note": db.load_build_log(S.student["id"], key, s["id"])["note"], "score": scores.get(s["id"])}
            for s in S.plan["sections"]}


def _document_preview(doc, kind, details, key, title):
    """Show what was written, the warnings, and the download button."""
    st.warning("Read every line. This is a draft written from your own notes. Replace each yellow [STUDENT: ...] mark with "
               "your real value, and check that every reference really exists before you submit. You must be able to "
               "explain all of it to your guide.")
    if kind == "paper":
        st.markdown(f"**{doc['title']}**")
        st.write(doc["abstract"])
        for s in doc["sections"]:
            with st.expander(s["heading"]):
                for p in s["paragraphs"]:
                    st.write(p)
        evid = _evidence_for_docs(key)
        data = docexport.paper_docx(doc, S.student, dict(reports.DEFAULT_DETAILS, **details), S.plan, evid, _base_refs(key))
        n_fig = sum(len(v) for v in figures.paper_items(doc, S.plan, None, evid).values())
        st.caption(f"The paper includes {n_fig} figures: the block diagram, a flow diagram and your own output screenshot.")
    else:
        st.markdown("**Abstract**")
        st.write(doc["abstract"])
        for n, ch in enumerate(doc["chapters"], 1):
            with st.expander(f"Chapter {n}: {ch['title']}"):
                for s in ch["sections"]:
                    st.markdown(f"**{s['heading']}**")
                    for p in s["paragraphs"]:
                        st.write(p)
        if not doc.get("diagrams") and not doc.get("partial") and S.get("book_demo") is not doc:
            st.info("This book was written before project-specific diagrams were added. Press the button to draw them "
                    "(your text is not changed).")
            if st.button("Draw diagrams for my book", key="draw_book_diagrams"):
                with st.spinner("Drawing diagrams for every chapter..."):
                    try:
                        _, _, facts_ = final_facts()
                        doc["diagrams"] = figures.generate_book_diagrams(facts_)
                        db.save_document(S.student["id"], "book", key, doc)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Could not draw the diagrams now: {e}")
        if S.get("book_demo") is not doc and not doc.get("partial"):
            with st.container(border=True):
                st.markdown("**Results and Discussion from your evidence**")
                st.caption("Press this after you have uploaded your screenshots and notes. It writes only the Results and "
                           "Discussion chapter again, from your notes, your screenshots, your answers and your section test "
                           "scores. The other chapters stay as they are.")
                if st.button("Rewrite Results and Discussion from my evidence", key="rewrite_results"):
                    bar = st.progress(0.0, text="Reading your evidence...")
                    try:
                        _, _, facts_ = final_facts()
                        doc = reports.rewrite_results(doc, facts_, S.plan, lambda f, t: bar.progress(min(f, 1.0), text=t))
                        db.save_document(S.student["id"], "book", key, doc)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Could not rewrite the chapter now: {e}")
        full = dict(reports.DEFAULT_DETAILS, **details)
        guides = {s["id"]: db.load_section(S.student["id"], key, s["id"]) for s in S.plan["sections"]}
        pages = reports.estimate_pages(doc, full, S.plan)
        st.metric("Estimated length", f"about {pages} pages", help="JNTUA books are usually 50 to 60 pages. "
                  "Diagrams, code and your own additions change the final count.")
        evid = _evidence_for_docs(key)
        observed = _observed_for_docs(key)
        layout = figures.book_layout(doc, S.plan, S.student["idea"], guides, evid, observed)
        st.metric("Figures and tables in the book", layout["count"],
                  help="Diagrams for every chapter, plus your own output screenshots from the build sections.")
        if layout["missing"]:
            st.caption("No screenshot yet for: " + "; ".join(layout["missing"]) + ". Upload one in the evidence check-in "
                       "of each section and it is placed in your book as a figure.")
        data = docexport.book_docx(doc, S.student, full, S.plan, S.chosen_title, S.student["idea"], guides, evid, observed, _base_refs(key))
    if doc.get("references") is not None and not doc["references"]:
        st.caption("No references were added by the AI. Add your own in the Word file (IEEE style).")
    st.download_button("Download as Word (.docx)", data, file_name=download_name(kind), mime=DOCX_MIME,
                       type="primary", key=f"dl_{kind}")



# ---------------------------------------------------------------------------
# Team projects
# ---------------------------------------------------------------------------
def team_view():
    heading("Team project", level=1)
    student = S.student
    team = db.get_team(student.get("team_id"))
    if not team:
        st.write("Working in a group? One person (the team lead) chooses the idea and makes the team. Everyone else joins "
                 f"with the 6-letter code. A team has up to {db.MAX_TEAM} members. Each member still reads, builds and takes "
                 "every test on their own account, so each person's marks are their own.")
        if student.get("idea"):
            if st.button("Make a team for my project", type="primary", key="team_make"):
                db.create_team(student["id"], buildguide.plan_key(student["idea"]))
                S.student = db.get_student(student["id"])
                st.rerun()
        else:
            st.info("Choose a project idea first (Project ideas), then come back to make a team.")
        st.subheader("Join a team")
        code = st.text_input("Team code from your team lead", key="team_code", max_chars=6)
        if st.button("Join", key="team_join"):
            joined, error = db.join_team(student["id"], code)
            if error:
                st.error(error)
            else:
                if not db.copy_project(joined["owner_id"], student["id"]):
                    st.warning("Joined, but the team lead has not chosen an idea yet. Press Refresh later.")
                for k in ("plan", "plan_mode", "chosen_title", "section_guide"):
                    S[k] = None
                S.student = db.get_student(student["id"])
                st.rerun()
    else:
        is_lead = team["owner_id"] == student["id"]
        st.metric("Team code", team["code"])
        st.caption("Share this code with your team. Members join from the Team page.")
        st.subheader("Members")
        track_found = foundation.track_key(fdomain(student), S.syllabus_mode) if student.get("domain") else ""
        rows = []
        for m in team["members"]:
            counts = db.passed_counts(m["id"])
            sections = sum(n for t, n in counts.items() if t != track_found)
            rows.append({"Name": m["name"] + (" (lead)" if m["id"] == team["owner_id"] else ""), "Roll number": m["roll_no"],
                         "Foundation topics passed": counts.get(track_found, 0), "Build sections passed": sections})
        st.dataframe(rows, hide_index=True)
        if not is_lead:
            st.caption("Your idea and plan come from the team lead. If the lead changed the plan, refresh it.")
            if st.button("Refresh from team lead", key="team_refresh"):
                db.copy_project(team["owner_id"], student["id"])
                for k in ("plan", "plan_mode", "chosen_title", "section_guide"):
                    S[k] = None
                S.student = db.get_student(student["id"])
                st.success("Updated from the team lead.")
        st.caption("The roll numbers are filled into your project book's team list automatically.")
        if st.button("Leave the team", key="team_leave"):
            db.leave_team(student["id"])
            S.student = db.get_student(student["id"])
            st.rerun()
    if st.button("Back to home", key="team_back"):
        go("home")


# ---------------------------------------------------------------------------
# Reviews and viva
# ---------------------------------------------------------------------------
def prep_view():
    heading("Reviews and viva", level=1)
    student = S.student
    if not student.get("idea"):
        go("ideas")
    load_plan()
    plan_, key, facts = final_facts()
    title = S.chosen_title or student["idea"]["title"]
    team = db.get_team(student.get("team_id"))
    team_line = ", ".join(f"{m['name']} ({m['roll_no']})" for m in team["members"]) if team else \
        f"{student['name']} ({student['roll_no']})"
    st.write("Slides for your three project reviews, likely viva questions with model answers, a demo script and a GitHub README. "
             "They are written from your own plan and notes. Read them, change them to match what you really did, and "
             "replace every [STUDENT: ...] mark with a real value.")
    labels = {"slides": ("Review slides (3 reviews)", "Write my slides"), "viva": ("Viva questions and answers", "Write viva questions"),
              "demo": ("Demo script", "Write my demo script"), "readme": ("GitHub README", "Write my README")}
    tabs = st.tabs([v[0] for v in labels.values()])
    for tab, kind in zip(tabs, labels):
        with tab:
            doc = db.load_document(student["id"], "prep_" + kind, key) or (S.get("prep_demo") or {}).get(kind)
            if st.button("Write again" if doc else labels[kind][1], type="primary", key=f"prep_write_{kind}"):
                with st.spinner("Writing (about a minute)..."):
                    try:
                        doc, is_demo = prep.write_piece(kind, facts, categories.of(student["idea"]))
                    except Exception as e:
                        st.error(f"Could not write it: {e}")
                        st.stop()
                if is_demo:
                    S.prep_demo = dict(S.get("prep_demo") or {}, **{kind: doc})
                else:
                    db.save_document(student["id"], "prep_" + kind, key, doc)
                st.rerun()
            if not doc:
                continue
            st.warning("Draft. Check every line against what you really built before you use it.")
            roll = student["roll_no"].replace("/", "-")
            if kind == "slides":
                for r in doc:
                    with st.expander(r["name"]):
                        for s in r["slides"]:
                            st.markdown(f"**{s['title']}**")
                            st.markdown("\n".join(f"- {b}" for b in s["bullets"]))
                st.download_button("Download slides (PowerPoint)", prep.slides_pptx(doc, title, team_line),
                                   file_name=f"{roll}_review_slides.pptx", key="dl_slides", type="primary",
                                   mime="application/vnd.openxmlformats-officedocument.presentationml.presentation")
            elif kind == "viva":
                group = None
                for i, q in enumerate(doc, 1):
                    if q["group"] != group:
                        group = q["group"]
                        st.subheader(group)
                    with st.expander(f"Q{i}. {q['question']}"):
                        st.write(q["answer"])
            elif kind == "demo":
                st.write(doc["opening"])
                for i, s in enumerate(doc["steps"], 1):
                    st.markdown(f"**Step {i} ({s['minutes']:g} min).** Show: {s['show']}  \nSay: {s['say']}")
                if doc["if_it_fails"]:
                    st.markdown("**If something goes wrong**\n" + "\n".join(f"- {f['problem']}: {f['fix']}" for f in doc["if_it_fails"]))
                st.write(doc["closing"])
            else:
                st.code(doc, language="markdown")
                st.download_button("Download README.md", doc, file_name="README.md", mime="text/markdown", key="dl_readme")
            if kind in ("viva", "demo"):
                viva = db.load_document(student["id"], "prep_viva", key) or (S.get("prep_demo") or {}).get("viva")
                demo = db.load_document(student["id"], "prep_demo", key) or (S.get("prep_demo") or {}).get("demo")
                st.download_button("Download viva and demo notes (Word)", prep.viva_docx(viva, demo, title),
                                   file_name=f"{roll}_viva_and_demo.docx", mime=DOCX_MIME, key=f"dl_viva_{kind}")
    if st.button("Back to home", key="prep_back"):
        go("home")


# ---------------------------------------------------------------------------
# Staff page
# ---------------------------------------------------------------------------
def staff_view():
    if not S.get("staff_ok"):
        go("home")
    heading("Staff page", level=1)
    t_reports, t_attempts, t_feedback = st.tabs(["Question reports", "Recent attempts and violations", "Feedback"])
    with t_feedback:
        summ = db.feedback_summary()
        if not summ["count"]:
            st.info("No feedback yet.")
        else:
            c1, c2 = st.columns(2)
            c1.metric("Responses", summ["count"])
            c2.metric("Average overall (out of 5)", summ["average"])
            if summ["aspects"]:
                st.bar_chart(summ["aspects"])
            rows = db.list_feedback(500)
            st.dataframe([{"When": r["created_at"], "Who": f"{r.get('name') or 'Visitor'} {r.get('roll_no') or ''}".strip(),
                           "Role": r["role"], "Overall": r["rating"], "Liked": r["liked"], "Problems": r["improve"],
                           "Suggestions": r["suggestion"]} for r in rows], hide_index=True)
            import csv, io
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["when", "who", "role", "overall", *db.FEEDBACK_ASPECTS, "liked", "problems", "suggestions"])
            for r in rows:
                w.writerow([r["created_at"], r.get("name") or "Visitor", r["role"], r["rating"],
                            *[r["ratings"].get(a, "") for a in db.FEEDBACK_ASPECTS], r["liked"], r["improve"], r["suggestion"]])
            st.download_button("Download feedback (CSV)", buf.getvalue(), file_name="ideopal_feedback.csv", mime="text/csv",
                               key="dl_feedback")
    with t_reports:
        reports_open = db.open_reports()
        if not reports_open:
            st.info("No open reports.")
        for r in reports_open:
            q = r["question"]
            with st.container(border=True):
                st.markdown(f"**{q.get('question', '')}**")
                for i, opt in enumerate(q.get("options", [])):
                    mark = " (marked correct)" if i == q.get("correct_index") else ""
                    st.write(f"{'ABCD'[i] if i < 4 else i + 1}. {opt}{mark}")
                st.caption(f"From {r['name']} ({r['roll_no']}): {r['reason']}. {r.get('detail') or ''}")
                c1, c2, c3 = st.columns(3)
                if c1.button("Accept: question is faulty", key=f"acc_{r['id']}"):
                    changed = db.resolve_report(r["id"], True)
                    st.success(f"Blocked. {changed} attempt(s) re-marked.")
                    st.rerun()
                if c2.button("Dismiss", key=f"dis_{r['id']}"):
                    db.resolve_report(r["id"], False)
                    st.rerun()
                if not r["track"].startswith("build") and not r["track"].startswith("demo:"):
                    if c3.button("Rewrite this lesson", key=f"rew_{r['id']}"):
                        db.forget_lesson(r["track"], r["topic_id"])
                        st.success("The lesson will be written again the next time a student opens it.")
    with t_attempts:
        rows = db.integrity_report(200)
        if rows:
            st.dataframe(rows, hide_index=True)
        else:
            st.info("No attempts yet.")
    if st.button("Back to home", key="staff_back"):
        go("home")


# ---------------------------------------------------------------------------
# Page controller
# ---------------------------------------------------------------------------
restore_login()
cookie_script()
if S.student is None:
    sign_in_view()
    if S.get("auth_step", "intro") != "intro":
        guest_feedback()
    st.stop()

if not db.has_consent(S.student):
    consent_view()
    st.stop()
adopt_old_foundations()

def invigilator_panel():
    """Sidebar tool for the teacher or lab invigilator: make exam codes and see rule violations."""
    admin = config.admin_password()
    if not admin:
        return          # nobody set up an invigilator password, so students do not see this panel at all
    with st.expander("Invigilator"):
        pw = st.text_input("Invigilator password", type="password", key="admin_pw")
        if not pw:
            return
        if pw != admin:
            st.error("Wrong password.")
            return
        S.staff_ok = True
        if st.button("Open the staff page", key="open_staff"):
            go("staff")
        if st.button("Make a new exam code", key="make_code"):
            S.new_code = db.make_exam_code(config.EXAM_CODE_MINUTES)
        if S.get("new_code"):
            code, expires = S.new_code
            st.markdown(f"### {code}")
            st.caption(f"Works until {expires[11:16]}. Tell the students this code.")
        if not config.REQUIRE_EXAM_CODE:
            st.caption("Codes are not required right now. Set PMAI_REQUIRE_EXAM_CODE=1 to turn this on.")
        rows = db.integrity_report(50)
        if rows:
            st.dataframe(rows, hide_index=True)


NAV_FOR_VIEW = {"home": "nav_home", "ideas": "nav_ideas", "topics": "nav_topics", "lesson": "nav_topics",
                "test": "nav_topics", "result": "nav_topics", "plan": "nav_plan", "section": "nav_plan",
                "stest": "nav_plan", "sresult": "nav_plan", "final": "nav_final", "prep": "nav_prep",
                "team": "nav_team", "privacy": "nav_privacy", "tools": "nav_tools", "feedback": "nav_feedback", "projects": "nav_projects"}
active = NAV_FOR_VIEW.get(S.view)
if active and not S.get(f"exam_in_progress"):
    st.markdown(f"<style>[data-testid='stSidebar'] .st-key-{active} button{{background:var(--accent_soft);"
                f"border-left:3px solid var(--accent);color:var(--accent_d)}}</style>", unsafe_allow_html=True)

with st.sidebar:
    st.markdown(ui.logo_html(120), unsafe_allow_html=True)
    project_line = ""
    if S.student.get("idea"):
        project_line = S.student["idea"]["title"]
    st.markdown(ui.profile_html(S.student["name"], S.student["roll_no"], project_line), unsafe_allow_html=True)
    if S.student.get("idea"):
        st.caption(f"{S.student['branch']}, {S.student['domain']}  |  {categories.tag_line(S.student['idea'])}")
    has_idea = bool(S.student.get("idea"))
    if st.button("Home", key="nav_home", icon=":material/home:"):
        go("home")
    if st.button("My projects", key="nav_projects", icon=":material/folder:"):
        go("projects")
    if st.button("Project ideas", key="nav_ideas", icon=":material/lightbulb:"):
        go("ideas")
    if st.button("Foundations", key="nav_topics", disabled=not has_idea, icon=":material/school:"):
        go("topics")
    if st.button("Plan and build", key="nav_plan", disabled=not has_idea, icon=":material/construction:"):
        S.plan = None
        go("plan")
    if st.button("Paper and book", key="nav_final", disabled=not has_idea, icon=":material/description:"):
        go("final")
    if st.button("Reviews and viva", key="nav_prep", disabled=not has_idea, icon=":material/slideshow:"):
        go("prep")
    if st.button("Set up: software and hardware", key="nav_tools", icon=":material/download:"):
        go("tools")
    if st.button("Team", key="nav_team", icon=":material/groups:"):
        go("team")
    if st.button("Privacy and data", key="nav_privacy", icon=":material/shield:"):
        go("privacy")
    if st.button("Give feedback", key="nav_feedback", icon=":material/rate_review:"):
        go("feedback")
    st.divider()
    st.selectbox("Video language", diagrams.LANGUAGES, key="video_lang")
    if not llm.has_key():
        st.warning("Demo mode (no API key)")
    invigilator_panel()
    if st.button("Log out", icon=":material/logout:"):
        end_login()
        st.rerun()
    st.markdown('<div class="pm-theme-hint">Light or dark: top-right menu, Settings, Theme.</div>', unsafe_allow_html=True)

{"home": home_view, "ideas": ideas_view, "topics": topics_view, "lesson": lesson_view,
 "test": test_view, "result": result_view, "plan": plan_view, "section": section_view,
 "stest": section_test_view, "sresult": section_result_view, "final": final_view, "prep": prep_view,
 "team": team_view, "privacy": privacy_view, "tools": tools_view, "feedback": feedback_view, "projects": projects_view, "staff": staff_view}[S.view]()
