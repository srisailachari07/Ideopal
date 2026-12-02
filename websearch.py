"""
websearch.py - a free backup web search that needs no Google quota.

It looks for recent research papers on arXiv and recent projects on GitHub, and turns
what it finds into short notes that the idea writer can use. No key is needed.
"""

import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ATOM = "{http://www.w3.org/2005/Atom}"
STOP = {"and", "of", "the", "for", "in", "on", "to", "a", "an", "with", "systems", "system", "design"}


def _get(url, timeout=8):
    request = urllib.request.Request(url, headers={"User-Agent": "Ideopal/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as reply:
        return reply.read()


def _words(topic):
    words = [w for w in re.findall(r"[A-Za-z0-9+#]+", topic) if w.lower() not in STOP]
    return words[:4]


def _clip(text, n=220):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "..."


def _arxiv_query(query, max_results):
    url = ("https://export.arxiv.org/api/query?search_query=" + urllib.parse.quote(query) +
           f"&sortBy=submittedDate&sortOrder=descending&max_results={max_results}")
    root = ET.fromstring(_get(url))
    found = []
    for entry in root.findall(ATOM + "entry"):
        title = _clip(entry.findtext(ATOM + "title"), 160)
        link = (entry.findtext(ATOM + "id") or "").strip()
        if title and link:
            found.append({"title": title, "summary": _clip(entry.findtext(ATOM + "summary")),
                          "url": link, "year": (entry.findtext(ATOM + "published") or "")[:4],
                          "source": "arXiv"})
    return found


def arxiv_search(topic, max_results=8):
    found = _arxiv_query(f'all:"{topic}"', max_results)
    words = _words(topic)
    if len(found) < 3 and words:
        found = _arxiv_query(" AND ".join(f"all:{w}" for w in words), max_results)
    return found


def github_search(topic, max_results=5):
    words = " ".join(_words(topic)) or topic
    url = ("https://api.github.com/search/repositories?q=" + urllib.parse.quote(words + " project") +
           f"&sort=updated&per_page={max_results}")
    data = json.loads(_get(url))
    return [{"title": r["full_name"], "summary": _clip(r.get("description") or "", 200),
             "url": r["html_url"], "year": (r.get("pushed_at") or "")[:4], "source": "GitHub"}
            for r in data.get("items", [])]


def search(topic):
    """Return (notes, sources, errors). It never raises: a failing site is just reported.
    Both sites are asked at the same time and we wait at most about 15 seconds."""
    import threading
    box = {}

    def work(name, fn):
        try:
            box[name] = fn(topic)
        except Exception as error:
            box[name] = error

    jobs = [("arXiv", arxiv_search), ("GitHub", github_search)]
    threads = [threading.Thread(target=work, args=job, daemon=True) for job in jobs]
    for t in threads:
        t.start()
    for t in threads:
        t.join(15)
    results, errors = [], []
    for name, _ in jobs:
        value = box.get(name)
        if value is None:
            errors.append(f"{name}: no answer in time")
        elif isinstance(value, Exception):
            errors.append(f"{name}: {value}")
        else:
            results.extend(value)
    notes = "\n".join(f"- {r['title']} ({r['source']}, {r['year']}): {r['summary']}" for r in results)
    sources = [{"title": f"{r['title']} ({r['source']})", "url": r["url"]} for r in results]
    return notes, sources, errors
