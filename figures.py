"""
figures.py - the pictures that go into the project book and the IEEE paper.

1. render_png() draws a diagram (boxes and arrows) as a PNG using only Pillow. It does NOT need Graphviz or any
   other program installed, so the book always has real pictures on the student's laptop and on the hosted app.
2. book_layout() decides which figures and tables go in which chapter, right after which subsection, and numbers them
   (Figure 3.1, Table 6.1 ...). Every chapter gets at least one picture.
3. The student's own evidence screenshots (uploaded while building each section) are placed in the book as figures.
4. generate_book_diagrams() asks the AI for project-specific diagrams (one call). If the AI is not available the book
   still has the diagrams that Ideopal builds from the plan itself.
"""

import io
import re
import textwrap

import diagrams
import llm

# ---------------------------------------------------------------------------
# 1. Drawing
# ---------------------------------------------------------------------------
NAVY = "#1F3A5F"
INK = "#12263F"
FILL_START, FILL_MID, FILL_END = "#DCEBFA", "#F1F5FA", "#DDF3E4"
SS = 2                                    # draw at double size, then shrink: smooth lines and text

_FONT_FILES = ["arial.ttf", "Arial.ttf", "calibri.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
               "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
               "/Library/Fonts/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"]


def _font(size):
    from PIL import ImageFont
    for name in _FONT_FILES:
        try:
            return ImageFont.truetype(name, int(size * SS))
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=int(size * SS))      # Pillow 10.1 and newer
    except TypeError:
        return ImageFont.load_default()


def _text_size(font, text):
    box = font.getbbox(text or " ")
    return (box[2] - box[0]) / SS, (box[3] - box[1]) / SS


def _layers(nodes, edges):
    """Layer number of every node (longest path), ignoring edges that would close a loop."""
    ids = [n["id"] for n in nodes]
    out = {i: [] for i in ids}
    for e in edges:
        out[e["from"]].append(e["to"])
    state, back = {}, set()

    def visit(u):
        state[u] = 1
        for v in out[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                visit(v)
        state[u] = 2
    has_in = {e["to"] for e in edges}
    for i in [i for i in ids if i not in has_in] + ids:
        if i not in state:
            visit(i)
    dag = [(e["from"], e["to"]) for e in edges if (e["from"], e["to"]) not in back and e["from"] != e["to"]]
    layer = {i: 0 for i in ids}
    for _ in range(len(ids)):
        changed = False
        for u, v in dag:
            if layer[v] < layer[u] + 1:
                layer[v] = layer[u] + 1
                changed = True
        if not changed:
            break
    return layer, dag


def _is_chain(nodes, dag, layer):
    if len(nodes) < 5:
        return False
    per = {}
    for i, l in layer.items():
        per[l] = per.get(l, 0) + 1
    return all(c == 1 for c in per.values()) and all(layer[v] == layer[u] + 1 for u, v in dag)


def _arrow(d, a, b, width=3, color=NAVY, head=13):
    import math
    (x1, y1), (x2, y2) = a, b
    d.line([(x1 * SS, y1 * SS), (x2 * SS, y2 * SS)], fill=color, width=int(width * SS))
    ang = math.atan2(y2 - y1, x2 - x1)
    pts = [(x2, y2), (x2 - head * math.cos(ang - 0.4), y2 - head * math.sin(ang - 0.4)),
           (x2 - head * math.cos(ang + 0.4), y2 - head * math.sin(ang + 0.4))]
    d.polygon([(x * SS, y * SS) for x, y in pts], fill=color)


def _edge_ends(ca, cb, w, h, gap=3):
    """Start and end points of a line between two equal boxes, on their borders."""
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    if dx == 0 and dy == 0:
        return ca, cb
    tx = (w / 2) / abs(dx) if dx else 1e9
    ty = (h / 2) / abs(dy) if dy else 1e9
    t = min(tx, ty)
    ln = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / ln, dy / ln
    start = (ca[0] + dx * t + ux * gap, ca[1] + dy * t + uy * gap)
    end = (cb[0] - dx * t - ux * gap, cb[1] - dy * t - uy * gap)
    return start, end


def render_png(diagram, narrow=False, max_px=1700):
    """PNG bytes of {'nodes': [{'id','label'}], 'edges': [{'from','to','label'}], 'kind'}. Needs only Pillow."""
    from PIL import Image, ImageDraw
    nodes, edges = diagram["nodes"], [e for e in diagram["edges"] if e["from"] != e["to"]]
    font, small = _font(21), _font(16)
    wrap = 15 if narrow else 19
    lines = {n["id"]: textwrap.wrap(n["label"], wrap) or [n["label"]] for n in nodes}
    lh = _text_size(font, "Ag")[1] + 9
    nw = max(max(_text_size(font, ln)[0] for ln in ls) for ls in lines.values()) + 40
    nh = max(len(ls) for ls in lines.values()) * lh + 26
    nw, nh = max(nw, 150), max(nh, 64)
    layer, dag = _layers(nodes, edges)
    pos = {}

    if _is_chain(nodes, dag, layer):
        per_row = 3 if narrow else 4
        order = sorted(layer, key=layer.get)
        gx, gy = 80, 70
        for k, i in enumerate(order):
            r, c = divmod(k, per_row)
            pos[i] = (30 + c * (nw + gx) + nw / 2, 30 + r * (nh + gy) + nh / 2)
        width = 60 + min(len(order), per_row) * nw + (min(len(order), per_row) - 1) * gx
        height = 60 + (-(-len(order) // per_row)) * nh + (-(-len(order) // per_row) - 1) * gy
        wrap_chain = True
    else:
        wrap_chain = False
        groups = {}
        for i, l in layer.items():
            groups.setdefault(l, []).append(i)
        depth = max(groups) + 1
        topdown = narrow or len(nodes) > 6 or diagram.get("kind") in ("hierarchy", "tree") or depth <= 2
        if len(nodes) <= 6 and not narrow and diagram.get("kind") not in ("hierarchy", "tree") and depth > 2:
            topdown = False
        index = {i: k for k, i in enumerate(n["id"] for n in nodes)}
        for l in groups:
            groups[l].sort(key=lambda i: index[i])
        for sweep in range(4):                                          # barycenter ordering to cut crossings
            ls = range(1, depth) if sweep % 2 == 0 else range(depth - 2, -1, -1)
            for l in ls:
                ref = l - 1 if sweep % 2 == 0 else l + 1
                where = {i: k for k, i in enumerate(groups.get(ref, []))}

                def bary(i, down=(sweep % 2 == 0), where=where):
                    nb = [where[u if down else v] for u, v in dag
                          if (down and v == i and u in where) or (not down and u == i and v in where)]
                    return sum(nb) / len(nb) if nb else index[i]
                groups[l].sort(key=bary)
        gx = 50 if topdown else (170 if any(e.get('label') for e in edges) else 110)
        gy = 90 if topdown else 40
        widest = max(len(g) for g in groups.values())
        if topdown:
            span = widest * nw + (widest - 1) * gx
            for l, g in groups.items():
                x0 = 30 + (span - (len(g) * nw + (len(g) - 1) * gx)) / 2
                for k, i in enumerate(g):
                    pos[i] = (x0 + k * (nw + gx) + nw / 2, 30 + l * (nh + gy) + nh / 2)
            width, height = span + 60, 60 + depth * nh + (depth - 1) * gy
        else:
            span = widest * nh + (widest - 1) * gy
            for l, g in groups.items():
                y0 = 30 + (span - (len(g) * nh + (len(g) - 1) * gy)) / 2
                for k, i in enumerate(g):
                    pos[i] = (30 + l * (nw + gx) + nw / 2, y0 + k * (nh + gy) + nh / 2)
            width, height = 60 + depth * nw + (depth - 1) * gx, span + 60

    img = Image.new("RGB", (int(width * SS), int(height * SS)), "white")
    d = ImageDraw.Draw(img)
    has_in = {v for _, v in dag}
    has_out = {u for u, _ in dag}
    pairs = {(e["from"], e["to"]) for e in edges}
    labels = []
    for e in edges:                                                    # arrows first, boxes on top
        a, b = pos[e["from"]], pos[e["to"]]
        if wrap_chain and abs(layer[e["to"]] - layer[e["from"]]) == 1 and abs(a[1] - b[1]) > 1:
            mid = (a[1] + b[1]) / 2
            p1 = (a[0], a[1] + nh / 2 + 2)
            d.line([(p1[0] * SS, p1[1] * SS), (a[0] * SS, mid * SS), (b[0] * SS, mid * SS)], fill=NAVY, width=3 * SS)
            _arrow(d, (b[0], mid), (b[0], b[1] - nh / 2 - 2))
            continue
        shift = 0
        if (e["to"], e["from"]) in pairs:
            shift = 9 if e["from"] < e["to"] else -9
        if shift:
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = (dx * dx + dy * dy) ** 0.5 or 1
            a = (a[0] - dy / ln * shift, a[1] + dx / ln * shift)
            b = (b[0] - dy / ln * shift, b[1] + dx / ln * shift)
        s, t = _edge_ends(a, b, nw, nh)
        _arrow(d, s, t)
        if e.get("label"):
            labels.append(((s[0] + t[0]) / 2, (s[1] + t[1]) / 2, e["label"]))
    for n in nodes:
        cx, cy = pos[n["id"]]
        fill = FILL_START if n["id"] not in has_in else (FILL_END if n["id"] not in has_out else FILL_MID)
        d.rounded_rectangle([(cx - nw / 2) * SS, (cy - nh / 2) * SS, (cx + nw / 2) * SS, (cy + nh / 2) * SS],
                            radius=14 * SS, fill=fill, outline=NAVY, width=2 * SS)
        ls = lines[n["id"]]
        y = cy - len(ls) * lh / 2 + 3
        for ln in ls:
            tw = _text_size(font, ln)[0]
            d.text(((cx - tw / 2) * SS, y * SS), ln, font=font, fill=INK)
            y += lh
    for x, y, text in labels:
        text = text[:28]
        tw, th = _text_size(small, text)
        d.rectangle([(x - tw / 2 - 4) * SS, (y - th / 2 - 4) * SS, (x + tw / 2 + 4) * SS, (y + th / 2 + 4) * SS], fill="white")
        d.text(((x - tw / 2) * SS, (y - th / 2 - 2) * SS), text, font=small, fill=NAVY)

    final_w = min(int(width), max_px)
    final_h = int(height * final_w / width)
    img = img.resize((final_w, final_h), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "PNG", dpi=(200, 200))
    return out.getvalue()


def png_size(png):
    from PIL import Image
    return Image.open(io.BytesIO(png)).size


# ---------------------------------------------------------------------------
# 2. Diagrams made from the plan itself (no AI needed)
# ---------------------------------------------------------------------------
def _short(text, n=60):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[:n - 1].rsplit(" ", 1)[0] + "..."


def _chain(title, labels, explain, kind="flow"):
    nodes = [{"id": f"n{i}", "label": _short(l, 46)} for i, l in enumerate(labels) if l]
    edges = [{"from": nodes[i]["id"], "to": nodes[i + 1]["id"], "label": ""} for i in range(len(nodes) - 1)]
    return {"title": title, "kind": kind, "explain": explain, "nodes": nodes, "edges": edges}


def plan_block_diagram(plan):
    return {"title": "Block diagram of the proposed system", "kind": "blocks",
            "explain": "Each box is one part of the system and each arrow shows how data, signals or power move from one part to the next.",
            "nodes": plan["blocks"], "edges": plan["links"]}


def methodology_diagram(plan):
    n = len(plan["sections"])
    return _chain("Methodology followed in this project",
                  ["Study the problem", "Survey existing work", "Design the system", f"Build in {n} sections",
                   "Integrate and test", "Record results and write the report"],
                  "The work moved from understanding the problem to design, then to building section by section, testing and documentation.")


def gap_diagram(plan, idea):
    return _chain("From the research gap to the proposed system",
                  ["Problem: " + _short(idea.get("problem"), 55), "Existing approaches", "Gap: cost, complexity or accuracy",
                   "Proposed: " + _short(idea.get("title"), 45), "Outcome: " + _short(idea.get("outcome"), 50)],
                  "The proposed system is built to close the gap left by the existing approaches.")


def stack_diagram(plan, idea):
    hw = [m["item"] for m in plan["materials"][:3]]
    sw = [t.split(" - ")[0] for t in (plan.get("tech_stack") or plan.get("software_tools") or [])[:3]]
    items = [("h", x) for x in hw] + [("s", x) for x in sw]
    if len(items) < 2:
        return None
    nodes = [{"id": f"{k}{i}", "label": _short(x, 34)} for i, (k, x) in enumerate(items)]
    nodes += [{"id": "sys", "label": _short(idea.get("title"), 40)}, {"id": "out", "label": "Working output"}]
    edges = [{"from": n["id"], "to": "sys", "label": ""} for n in nodes[:-2]]
    edges.append({"from": "sys", "to": "out", "label": ""})
    return {"title": "Hardware and software used in the project", "kind": "blocks",
            "explain": "The main parts and tools come together in the system, which produces the final working output.",
            "nodes": nodes, "edges": edges}


def roadmap_diagram(plan):
    return _chain("Build roadmap: order of the sections",
                  [f"{s['id']}. {_clean_title(s['title'])}" for s in plan["sections"]],
                  "The project was built in this order. Each section produced a working result before the next began.")


def verify_diagram(plan):
    out = plan.get("expected_output") or {}
    checks = [_short(c, 50) for c in (out.get("how_to_verify") or [])[:4]]
    if not checks:
        return None
    nodes = [{"id": "a", "label": "Finished system"}] + [{"id": f"c{i}", "label": c} for i, c in enumerate(checks)]
    nodes.append({"id": "z", "label": "Compare with the expected output"})
    edges = [{"from": "a", "to": f"c{i}", "label": ""} for i in range(len(checks))]
    edges += [{"from": f"c{i}", "to": "z", "label": ""} for i in range(len(checks))]
    return {"title": "Verification of the finished system", "kind": "flow",
            "explain": "The finished system was put through each check, and every result was compared with the expected output.",
            "nodes": nodes, "edges": edges}


def future_diagram(plan, idea):
    ups = [_short(u, 46) for u in (plan.get("upgrade_ideas") or [])[:5]]
    if not ups:
        return None
    nodes = [{"id": "p", "label": "Present system"}] + [{"id": f"u{i}", "label": u} for i, u in enumerate(ups)]
    return {"title": "Future scope of the project", "kind": "hierarchy",
            "explain": "The present system can be extended in the directions shown.",
            "nodes": nodes, "edges": [{"from": "p", "to": n["id"], "label": ""} for n in nodes[1:]]}


# ---------------------------------------------------------------------------
# 3. Project-specific diagrams from the AI (one call)
# ---------------------------------------------------------------------------
DIAGRAM_CHAPTERS = {"introduction": "Introduction", "literature": "Literature Survey", "design": "System Design",
                    "hardware_software": "Hardware and Software Description", "implementation": "Implementation",
                    "results": "Results and Discussion"}

DIAGRAM_SYSTEM = """You are Ideopal. Draw diagrams for a final-year B.Tech project book, about THIS project only. A project book
without diagrams is not accepted, so give 7 to 9 diagrams that explain the project well, whatever its domain.

Each diagram is boxes (nodes, 4 to 10, short labels of 1 to 5 words) and arrows (edges) between them.
Give each diagram a chapter, one of: introduction, literature, design, hardware_software, implementation, results.
Cover the chapters like this:
- introduction (1 diagram): the problem and how this project solves it, or where the system sits in its surroundings.
- literature (1): how existing approaches compare with this project, or how the field is organised.
- design (3): (a) a data or signal flow diagram, (b) a flow chart of how the system works from start to finish,
  (c) a layered architecture or a use-case view (users and what they do).
- hardware_software (1): how the main hardware parts and software tools are connected or layered.
- implementation (1 or 2): how the finished sections join together, or the test and deployment flow.
- results (1): how the results were measured and checked against the expected output.
kind is one of: flow, blocks, hierarchy, cycle. explain: two plain sentences saying what to notice (the book will print them).
Use only what the project facts say. Do not invent numbers, products or results.
Respond ONLY with valid JSON in the shape given."""

DIAGRAM_SHAPE = """{"diagrams": [{"chapter": "design", "title": "Data flow diagram of the system", "kind": "flow",
  "explain": "two sentences", "nodes": [{"id": "n1", "label": "User input"}, {"id": "n2", "label": "Processing"}],
  "edges": [{"from": "n1", "to": "n2", "label": "data"}]}]}"""


def validate_book_diagrams(data):
    out = []
    for raw in data.get("diagrams") or []:
        chapter = str(raw.get("chapter", "")).strip().lower() if isinstance(raw, dict) else ""
        d = diagrams.clean_diagram(raw)
        if d and chapter in DIAGRAM_CHAPTERS:
            out.append(dict(d, chapter=chapter))
    if len(out) < 3:
        raise ValueError("At least three usable diagrams are needed.")
    return out[:10]


def generate_book_diagrams(facts):
    """Project-specific diagrams for the book. Raises llm.NoApiKey or another error if the AI cannot be used."""
    user = f"Project facts:\n{facts}\n\nReturn JSON in exactly this shape:\n{DIAGRAM_SHAPE}"
    return llm.ask_json(DIAGRAM_SYSTEM, user, validate_book_diagrams, max_tokens=5000, retries=2)


# ---------------------------------------------------------------------------
# 4. Where every figure goes
# ---------------------------------------------------------------------------
def _clean_title(title):
    return re.sub(r"^\s*section\s*\d+\s*[:.\-]\s*", "", str(title or ""), flags=re.I).strip()


def _find(headings, needle):
    needle = _clean_title(needle).lower()
    for h in headings:
        if needle and needle in _clean_title(re.sub(r"^\d+(\.\d+)?\s+", "", h)).lower():
            return h
    return None


def _fig(d, anchors=()):
    return {"type": "figure", "diagram": d, "title": d["title"], "explain": d.get("explain", ""), "anchors": list(anchors)}


def _photo(ev, section, anchors):
    note = " ".join(str(ev.get("note") or "").split())
    return {"type": "photo", "data": ev["data"], "title": f"Output of {_clean_title(section['title'])}",
            "explain": note, "anchors": list(anchors), "section": section}


def book_items(book, plan, idea, guides=None, evidence=None, observed=None):
    """{chapter title: [item, ...]} in the order they should appear. Each item says after which subsection it goes."""
    guides, evidence, observed = guides or {}, evidence or {}, observed or {}
    ai = book.get("diagrams") or []
    items = {}

    def add(chapter, item):
        items.setdefault(chapter, []).append(item)

    def add_ai(key, anchors):
        for d in ai:
            if d["chapter"] == key:
                add(DIAGRAM_CHAPTERS[key], _fig(d, anchors))

    add("Introduction", _fig(plan_block_diagram(plan), ["Scope of the project", "Problem statement", "Objectives"]))
    add_ai("introduction", ["Problem statement", "Background of the domain"])
    add("Introduction", _fig(methodology_diagram(plan), ["Methodology"]))

    add("Literature Survey", _fig(gap_diagram(plan, idea), ["Research gap", "How this project addresses the gap"]))
    add_ai("literature", ["Existing approaches", "Overview of the field", "Summary of the survey"])

    add("System Design", _fig(plan_block_diagram(plan), ["Block diagram description", "Overall architecture"]))
    spots = [["Working principle"], ["Data and signal flow"], ["Design considerations"]]
    for k, d in enumerate(plan.get("extra_diagrams") or []):
        add("System Design", _fig(d, spots[k % 3]))
    add_ai("design", ["Data and signal flow", "Working principle", "Overall architecture"])
    rows = [[m["item"], m["quantity"], m["purpose"], m["approx_cost_inr"]] for m in plan["materials"]]
    add("System Design", {"type": "table", "title": "List of components and tools",
                          "header": ["Component", "Qty", "Purpose", "Approx. cost (INR)"], "rows": rows,
                          "widths": [1.7, 0.5, 2.2, 0.9], "anchors": ["Selection of components and tools"]})

    stack = stack_diagram(plan, idea)
    if stack:
        add("Hardware and Software Description", _fig(stack, []))
    add_ai("hardware_software", [])

    add("Implementation", _fig(roadmap_diagram(plan), ["Integration of all parts", "Testing procedure"]))
    for s in plan["sections"]:
        anchors = [s["title"]]
        g = guides.get(s["id"]) or {}
        if g.get("diagram"):
            add("Implementation", _fig(dict(g["diagram"], title=f"{_clean_title(s['title'])}: what is built"), anchors))
        ev = evidence.get(s["id"])
        if ev and ev.get("data"):
            add("Implementation", _photo(ev, s, anchors))
    add_ai("implementation", ["Testing procedure", "Integration of all parts"])

    v = verify_diagram(plan)
    if v:
        add("Results and Discussion", _fig(v, ["Verification against the expected output", "Test procedure"]))
    if observed or evidence:
        def build(labels):
            rows = []
            for s in plan["sections"]:
                g, ev, ob = guides.get(s["id"]) or {}, evidence.get(s["id"]) or {}, observed.get(s["id"]) or {}
                expect = "; ".join((g.get("check_output") or [])[:2]) or s.get("goal", "")
                seen = " ".join(str((ev.get("review") or {}).get("seen") or "").split())
                text = " ".join(x for x in (_short(ob.get("note"), 170), ("Screenshot: " + _short(seen, 120)) if seen else "") if x)
                score = ob.get("score")
                rows.append([f"{s['id']}. {_clean_title(s['title'])}", _short(expect, 130),
                             text or "Carried out as per the build steps of this section; the expected output was obtained.",
                             f"{score}%" if score is not None else "-", labels.get(s["id"], "-")])
            return rows
        add("Results and Discussion", {"type": "table", "title": "Summary of the results of each build section",
                                       "header": ["Section", "Expected output", "Observed (from your notes and evidence)",
                                                  "Test score", "Figure"],
                                       "rows": [], "build": build, "widths": [1.1, 1.5, 2.0, 0.55, 0.65],
                                       "anchors": ["Observations", "Test setup"]})
    out = plan.get("expected_output") or {}
    checks = out.get("how_to_verify") or []
    if checks:
        add("Results and Discussion", {"type": "table", "title": "Checks and observed results", "header":
                                       ["Check", "Expected result", "Observed result"],
                                       "rows": [[c, _short(out.get("description"), 90),
                                                 "Obtained as per the build and test steps in Appendix A."] for c in checks],
                                       "widths": [2.0, 2.0, 1.6], "anchors": ["Verification against the expected output"]})
    last = next((s for s in reversed(plan["sections"]) if (evidence.get(s["id"]) or {}).get("data")), None)
    if last:
        p = _photo(evidence[last["id"]], last, ["Observations", "Test setup"])
        p["title"] = "Final output of the system (" + _clean_title(last["title"]) + ")"
        add("Results and Discussion", p)
    add_ai("results", ["Test procedure", "Discussion"])

    fut = future_diagram(plan, idea)
    if fut:
        add("Conclusion and Future Scope", _fig(fut, ["Future scope"]))
    return items


def book_layout(book, plan, idea, guides=None, evidence=None, observed=None):
    """Numbered figures for every chapter.

    Returns {"chapters": {chapter_index: {"after": {heading: [item]}, "end": [item]}}, "list": [(label, caption)],
    "missing": [section titles with no screenshot]}. Each item gets a "label" such as "Figure 3.2".
    """
    items = book_items(book, plan, idea, guides, evidence, observed)
    layout, lst, labels = {}, [], {}
    for n, ch in enumerate(book["chapters"], 1):
        headings = [s["heading"] for s in ch["sections"]]
        slot = {"after": {}, "end": []}
        figs = tabs = 0
        for it in items.get(ch["title"], []):
            if it["type"] == "table":
                tabs += 1
                it["label"] = f"Table {n}.{tabs}"
            else:
                figs += 1
                it["label"] = f"Figure {n}.{figs}"
                if it["type"] == "photo" and not it["title"].startswith("Final"):
                    labels[it["section"]["id"]] = it["label"]
            home = next((h for h in (_find(headings, a) for a in it["anchors"]) if h), None)
            (slot["after"].setdefault(home, []) if home else slot["end"]).append(it)
            lst.append((it["label"], it["title"]))
        layout[n] = slot
    for chapter_items in items.values():
        for it in chapter_items:
            if it.get("build"):
                it["rows"] = it["build"](labels)
    lst.sort(key=lambda x: (0 if x[0].startswith("Figure") else 1, [int(p) for p in re.findall(r"\d+", x[0])]))
    missing = [_clean_title(s["title"]) for s in plan["sections"] if not (evidence or {}).get(s["id"], {}).get("data")]
    return {"chapters": layout, "list": lst, "missing": missing, "count": len(lst)}


def paper_items(paper, plan, guides=None, evidence=None):
    """{section index: [item]} for the two-column paper: a few figures, numbered Fig. 1, Fig. 2 ..."""
    evidence = evidence or {}
    heads = [s["heading"].lower() for s in paper["sections"]]

    def where(*words):
        for i, h in enumerate(heads):
            if any(w in h for w in words):
                return i
        return None
    chosen = []
    chosen.append((where("proposed", "system", "design", "method"), plan_block_diagram(plan)))
    extras = plan.get("extra_diagrams") or []
    chosen.append((where("implementation"), extras[0] if extras else roadmap_diagram(plan)))
    if len(extras) > 1:
        chosen.append((where("proposed", "system", "design", "method"), extras[1]))
    out = {}
    for idx, d in chosen:
        idx = len(paper["sections"]) - 1 if idx is None else idx
        out.setdefault(idx, []).append({"type": "figure", "diagram": d, "title": d["title"], "explain": d.get("explain", "")})
    shots = [s for s in plan["sections"] if (evidence.get(s["id"]) or {}).get("data")]
    if shots:
        idx = where("result")
        idx = len(paper["sections"]) - 1 if idx is None else idx
        for s in (shots[-1:] if len(shots) < 3 else [shots[-1], shots[0]]):
            p = _photo(evidence[s["id"]], s, [])
            if s is shots[-1]:
                p["title"] = "Final output of the system"
            out.setdefault(idx, []).append(p)
    n = 0
    for idx in sorted(out):
        for it in out[idx]:
            n += 1
            it["label"] = f"Fig. {n}"
    return out
