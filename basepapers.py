"""
basepapers.py - find three real IEEE base papers for a project.

Papers come from Crossref (a free public index of DOIs, no key needed), limited to IEEE's DOI prefix 10.1109. Nothing is invented:
every paper listed has a DOI that the student can open. The student must still open each one and read it. If Crossref
cannot be reached, the page offers a link to search IEEE Xplore directly.
"""
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime

CROSSREF = "https://api.crossref.org/works"
STOP = set("a an and or of the for in on to with by from using based via into over under is are be as at its this that "
           "system systems design approach study analysis new novel framework model modeling modelling method methods".split())
UA = "Ideopal/1.0 (student project mentor; mailto:ideopal.app@gmail.com)"


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2 and w not in STOP]


def queries_for(idea, domain, plan=None):
    """Four different searches, from the exact title to the technology words."""
    title = (idea or {}).get("title", "")
    stack = " ".join(str(t) for t in ((plan or {}).get("tech_stack") or (idea or {}).get("tech_stack") or [])[:6])
    out = [title, f"{domain} {' '.join(tokens(title)[:4])}", ((idea or {}).get("problem") or "")[:160], f"{domain} {stack}".strip()]
    seen, res = set(), []
    for q in out:
        q = " ".join(q.split())
        if q and q.lower() not in seen:
            seen.add(q.lower())
            res.append(q)
    return res


def _fetch(query, kind, rows=15, timeout=10):
    params = {"query.bibliographic": query, "filter": f"prefix:10.1109,type:{kind}", "rows": rows,
              "select": "DOI,title,author,issued,container-title,volume,issue,page,type,abstract,is-referenced-by-count"}
    url = CROSSREF + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as reply:
        return json.loads(reply.read().decode("utf-8")).get("message", {}).get("items", [])


def _year(item):
    try:
        return int(item["issued"]["date-parts"][0][0])
    except (KeyError, IndexError, TypeError, ValueError):
        return 0


def _clean_abstract(text):
    return " ".join(re.sub(r"<[^>]+>", " ", text or "").split())


def normalise(item):
    title = " ".join((item.get("title") or [""])[0].split())
    if not title or not item.get("DOI"):
        return None
    authors, affs = [], []
    for a in item.get("author") or []:
        for af in a.get("affiliation") or []:
            name = " ".join(str(af.get("name", "")).split())
            if name and name not in affs:
                affs.append(name)
        family = (a.get("family") or "").strip()
        given = (a.get("given") or "").strip()
        if family:
            authors.append(" ".join(f"{p[0]}." for p in re.split(r"[\s-]+", given) if p) + (" " if given else "") + family)
    return {"title": title, "doi": item["DOI"], "year": _year(item), "authors": authors,
            "venue": " ".join((item.get("container-title") or [""])[0].split()), "volume": item.get("volume", ""),
            "issue": item.get("issue", ""), "pages": item.get("page", ""), "type": item.get("type", ""),
            "affiliations": affs, "abstract": _clean_abstract(item.get("abstract", "")), "cited": item.get("is-referenced-by-count", 0) or 0,
            "url": "https://doi.org/" + item["DOI"]}


def score(paper, want, this_year=None):
    """More shared keywords with the project, newer, and cited more = higher."""
    this_year = this_year or datetime.now().year
    t = set(tokens(paper["title"]))
    a = set(tokens(paper["abstract"]))
    w = set(want)
    s = 3 * len(t & w) + len((a - t) & w)
    if paper["year"] >= this_year - 6:
        s += 3
    elif paper["year"] >= this_year - 10:
        s += 1
    s += min(paper["cited"], 100) / 50.0
    return s


def ieee_citation(p):
    names = p["authors"]
    who = ", ".join(names[:-1]) + (", and " if len(names) > 2 else " and ") + names[-1] if 1 < len(names) <= 6 else (
        names[0] if len(names) == 1 else (names[0] + " et al." if names else "Anonymous"))
    parts = [f'{who}, "{p["title"]}," {p["venue"]}' if p["venue"] else f'{who}, "{p["title"]},"']
    if p["volume"]:
        parts.append(f"vol. {p['volume']}")
    if p["issue"]:
        parts.append(f"no. {p['issue']}")
    if p["pages"]:
        parts.append(f"pp. {p['pages']}")
    if p["year"]:
        parts.append(str(p["year"]))
    return ", ".join(parts) + f", doi: {p['doi']}."


def find(idea, domain, plan=None, fetch=_fetch, count=3, this_year=None):
    """Return (papers, error). Up to `count` IEEE papers, best match first. error is "" when Crossref answered."""
    want = tokens(" ".join([(idea or {}).get("title", ""), domain, " ".join(str(t) for t in ((plan or {}).get("tech_stack") or []))]))
    pool, errors = {}, []
    for q in queries_for(idea, domain, plan):
        for kind in ("journal-article", "proceedings-article"):
            try:
                for item in fetch(q, kind):
                    p = normalise(item)
                    if p and p["doi"].lower() not in pool:
                        pool[p["doi"].lower()] = p
            except Exception as error:
                errors.append(str(error)[:80])
    ranked = sorted(pool.values(), key=lambda p: -score(p, want, this_year))
    ranked = [p for p in ranked if len(set(tokens(p["title"] + " " + p["abstract"])) & set(want)) >= 2]
    chosen, titles = [], set()
    for p in ranked:
        key = " ".join(tokens(p["title"])[:6])
        if key in titles:
            continue
        titles.add(key)
        chosen.append(p)
        if len(chosen) == count:
            break
    for p in chosen:
        p["citation"] = ieee_citation(p)
    if not chosen:
        return [], ("Could not reach the paper index right now. " if errors else "No close IEEE match was found. ") + \
            "Use the IEEE Xplore search link below."
    return chosen, ""


def xplore_link(idea, domain):
    q = " ".join(tokens((idea or {}).get("title", ""))[:6]) or domain
    return "https://ieeexplore.ieee.org/search/searchresult.jsp?queryText=" + urllib.parse.quote(q)


def reading_note(p):
    """Plain reading guidance for one paper, the same for every project (no claims about the paper's content)."""
    return ("Read the abstract and conclusion first, then the method and the results table. Write down: the problem it solves, "
            "the method it uses, the data or hardware it uses, and the result it reports. Use it in your Literature Survey and "
            "compare your result with its result.")


def why_prompt(idea, papers):
    lines = "\n".join(f"{i + 1}. {p['title']} ({p['venue']}, {p['year']})" for i, p in enumerate(papers))
    return ("Project: " + (idea or {}).get("title", "") + ". Problem: " + (idea or {}).get("problem", "") +
            "\nFor each paper below write ONE sentence (max 30 words) saying how a student could use it as a base for this project. "
            "Judge only from the title, say 'may' not 'does', and do not invent results or numbers.\n" + lines +
            '\nReturn JSON only: {"why": ["sentence 1", "sentence 2", "sentence 3"]}')


def add_why(idea, papers, ask_json, has_key):
    """Optionally add a one-line 'how to use it'. Never blocks: the list is already complete without it."""
    if not papers or not has_key():
        return papers

    def validate(data):
        why = [str(x).strip() for x in data.get("why", [])]
        if len(why) < len(papers) or not all(why):
            raise ValueError("need one sentence per paper")
        return why

    try:
        why = ask_json("You are a careful project mentor. Never invent facts about papers.", why_prompt(idea, papers), validate,
                       max_tokens=600)
        for p, w in zip(papers, why):
            p["why"] = w
    except Exception:
        pass
    return papers


def as_references(papers):
    """The IEEE citation strings, ready to add to a paper or book reference list."""
    return [p.get("citation") or ieee_citation(p) for p in papers or []]


# ---- more detail for each paper: abstract and affiliations from Semantic Scholar, then a reading summary -------------
S2_BATCH = "https://api.semanticscholar.org/graph/v1/paper/batch?fields=title,abstract,tldr,url,paperId,authors.name,authors.affiliations,venue,year"


def _s2_batch(dois, timeout=12):
    body = json.dumps({"ids": [f"DOI:{d}" for d in dois]}).encode()
    req = urllib.request.Request(S2_BATCH, data=body, headers={"User-Agent": UA, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as reply:
        return json.loads(reply.read().decode("utf-8"))


def s2_search_link(p):
    return "https://www.semanticscholar.org/search?q=" + urllib.parse.quote(p["title"])


def enrich(papers, fetch=_s2_batch):
    """Add the abstract, affiliations and a Semantic Scholar link. Failure only means fewer details, never an error."""
    for p in papers:
        p.setdefault("s2_url", s2_search_link(p))
    try:
        rows = fetch([p["doi"] for p in papers]) or []
    except Exception:
        return papers
    for p, row in zip(papers, rows):
        if not row:
            continue
        if row.get("paperId"):
            p["s2_url"] = "https://www.semanticscholar.org/paper/" + row["paperId"]
        if not p.get("abstract") and row.get("abstract"):
            p["abstract"] = " ".join(row["abstract"].split())
        if row.get("tldr") and row["tldr"].get("text"):
            p["tldr"] = row["tldr"]["text"]
        affs = []
        for a in row.get("authors") or []:
            for af in a.get("affiliations") or []:
                if af and af not in affs and af not in p.get("affiliations", []):
                    affs.append(af)
        p["affiliations"] = (p.get("affiliations") or []) + affs
    return papers


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if len(s.strip()) > 20]


NOT_STATED = "Not stated in the abstract. Open the paper and read it, then write it here."


def simple_analysis(p):
    """No AI: pick sentences out of the real abstract. Nothing is added that the abstract does not say."""
    sents = _sentences(p.get("abstract", ""))
    if not sents:
        return {"problem": NOT_STATED, "method": NOT_STATED, "results": NOT_STATED}
    method = [s for s in sents if re.search(r"\b(propose|present|introduc|develop|use|using|based on|employ|design|implement)", s, re.I)]
    results = [s for s in sents if re.search(r"\d", s) and re.search(r"%|dB|mW|MHz|GHz|ns|ms|accuracy|reduc|improv|achiev|gain|error", s, re.I)]
    return {"problem": " ".join(sents[:2]), "method": " ".join(method[:2]) or NOT_STATED, "results": " ".join(results[:2]) or
            "No numbers are given in the abstract. Open the paper and copy the key results table here."}


def analysis_prompt(idea, papers, plan=None):
    items = "\n\n".join(f"PAPER {i + 1}: {p['title']} ({p['venue']}, {p['year']})\nABSTRACT: {p.get('abstract') or '(no abstract available)'}"
                        for i, p in enumerate(papers))
    return (f"The student's project: {idea.get('title', '')}\nProblem: {idea.get('problem', '')}\n"
            f"Software or tools: {', '.join(str(t) for t in ((plan or {}).get('software_tools') or idea.get('software_needed') or [])[:8])}\n\n"
            f"{items}\n\n"
            "For EACH paper write three short fields using ONLY its abstract: problem (what problem it addresses), method (how it solves it), "
            f"results (the key quantitative results, copying numbers exactly as written). If the abstract does not say, write exactly: {NOT_STATED} "
            "Never invent a number, method or result. Then write 'synthesis': one paragraph of 90 to 140 words connecting ALL the papers "
            "to the student's project and its simulation or software framework: what each paper contributes, what they leave open, and what "
            "the student's project adds. Use 'may' where the abstracts do not prove it.\n"
            'Return JSON only: {"papers": [{"problem": "", "method": "", "results": ""}], "synthesis": ""}')


def analyse(idea, papers, ask_json, has_key, plan=None):
    """Fill problem, method and results for each paper and write the synthesis. Returns (papers, synthesis)."""
    for p in papers:
        p.update(simple_analysis(p))
    fallback = ("These papers are the base for your project. After reading them, write here how each one contributes to "
                f"{idea.get('title', 'your project')}, what they leave open, and what your project adds.")
    if not papers or not has_key():
        return papers, fallback

    def validate(data):
        rows = data.get("papers") or []
        syn = " ".join(str(data.get("synthesis", "")).split())
        if len(rows) < len(papers) or len(syn.split()) < 30:
            raise ValueError("incomplete analysis")
        return [{k: " ".join(str(r.get(k, "")).split()) or NOT_STATED for k in ("problem", "method", "results")} for r in rows], syn

    try:
        rows, syn = ask_json("You are a careful research mentor. You summarise only what the abstract states.",
                             analysis_prompt(idea, papers, plan), validate, max_tokens=2500)
        for p, r in zip(papers, rows):
            p.update(r)
        return papers, syn
    except Exception:
        return papers, fallback
