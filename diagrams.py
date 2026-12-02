"""
diagrams.py - diagrams and learning links.

The AI describes a diagram as boxes (nodes) and arrows (edges). We turn that into Graphviz text,
and the app draws it. This works for block diagrams, flow charts, hierarchies and cycles.
It cannot draw circuit schematics or waveforms reliably, so for those we give links to real
textbook-quality pictures instead.

We also build YouTube search links. We do NOT make up individual video addresses, because an
invented address is often wrong. A search link always works.
"""

import textwrap
import urllib.parse

LANGUAGES = ["English", "Telugu", "Hindi"]

# Well-known free teaching sources. The app only builds a YouTube search for "<name> <topic>".
CHANNELS = ["NPTEL", "Neso Academy", "Gate Smashers", "Jenny's Lectures", "Learn Engineering",
            "MIT OpenCourseWare"]


def _text(value, limit=80):
    return " ".join(str(value or "").split())[:limit]


def clean_diagram(raw):
    """Check a diagram described by the AI. Returns a clean dict, or None if it is not usable."""
    if not isinstance(raw, dict):
        return None
    nodes = []
    for n in raw.get("nodes") or []:
        if isinstance(n, dict) and _text(n.get("id")) and _text(n.get("label")):
            nodes.append({"id": _text(n["id"]), "label": _text(n["label"])})
    nodes = nodes[:14]
    ids = {n["id"] for n in nodes}
    edges = []
    for e in raw.get("edges") or []:
        if isinstance(e, dict) and _text(e.get("from")) in ids and _text(e.get("to")) in ids:
            edges.append({"from": _text(e["from"]), "to": _text(e["to"]), "label": _text(e.get("label"), 40)})
    if len(nodes) < 2 or not edges:
        return None
    kind = _text(raw.get("kind"), 20).lower()
    return {"title": _text(raw.get("title"), 90) or "Diagram", "kind": kind if kind else "flow",
            "explain": " ".join(str(raw.get("explain") or "").split()), "nodes": nodes, "edges": edges}


def _esc(text):
    return str(text).replace("\\", "\\\\").replace('"', '\\"')


def _label(text):
    return "\\n".join(_esc(line) for line in textwrap.wrap(str(text), 22) or [""])


def dot(nodes, edges, direction="LR"):
    """Graphviz text for nodes [{'id','label'}] and edges [{'from','to','label'}]."""
    lines = ["digraph G {", f"  rankdir={direction};",
             '  node [shape=box, style="rounded,filled", fillcolor="#E8F0FE", fontsize=12];']
    for n in nodes:
        lines.append(f'  "{_esc(n["id"])}" [label="{_label(n["label"])}"];')
    for e in edges:
        label = f' [label="{_esc(e["label"])}"]' if e.get("label") else ""
        lines.append(f'  "{_esc(e["from"])}" -> "{_esc(e["to"])}"{label};')
    lines.append("}")
    return "\n".join(lines)


def dot_for_diagram(diagram):
    """Pick a sensible direction: hierarchies and long flows go top to bottom."""
    top_down = diagram["kind"] in ("hierarchy", "tree") or len(diagram["nodes"]) > 6
    return dot(diagram["nodes"], diagram["edges"], "TB" if top_down else "LR")


def youtube_search_url(query, language="English"):
    q = query if language in ("", "English", None) else f"{query} in {language}"
    return "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(q)


def channel_links(topic, language="English"):
    return [(name, youtube_search_url(f"{name} {topic}", language)) for name in CHANNELS]


def image_links(query):
    q = urllib.parse.quote_plus(query)
    return [("Google Images", f"https://www.google.com/search?tbm=isch&q={q}"),
            ("Wikimedia Commons", f"https://commons.wikimedia.org/w/index.php?search={q}&ns6=1&ns0=1")]
