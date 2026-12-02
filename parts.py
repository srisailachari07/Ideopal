"""
parts.py - turns the plan's materials into a buying list: price ranges, store search links, a total, and an Excel file.

The links are store SEARCH pages built in code from the part's name. They are never invented product pages, so
they cannot be wrong or dead. Prices come from the plan (approximate), so the app tells the student to compare stores:
the same compatible board can differ by a few hundred rupees between shops.
"""

import io
import re
import urllib.parse

# name, search page. Robocraze, ThinkRobotics and ElectronicsComp search pages were opened and checked. Amazon.in is the
# usual search address; it could not be opened automatically, but works in a normal browser.
STORES = [
    ("Robocraze", "https://robocraze.com/search?q={q}"),
    ("ThinkRobotics", "https://thinkrobotics.com/search?q={q}"),
    ("ElectronicsComp", "https://www.electronicscomp.com/search?search={q}"),
    ("Amazon.in", "https://www.amazon.in/s?k={q}"),
]

BUY_TIPS = [
    "Compare at least two stores. The same compatible board or sensor can cost a few hundred rupees less in one shop.",
    "Compatible or clone boards are fine for learning and cost much less than official ones. Check the reviews.",
    "Buy the whole list in one order when you can, so you pay delivery once. Ask your team to share it.",
    "Ask your lab or seniors first. Many colleges and seniors have boards, cables and sensors to lend.",
    "Keep the bill. Your guide may ask for it, and it is needed for any warranty claim.",
    "Do not pay for a part you can test in free software first (for example a circuit simulator).",
]


def _number(text):
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(text))
    return float(m.group(0).replace(",", "")) if m else None


def parse_money(text):
    """'250' -> (250, 250). 'Rs. 300 to 500' -> (300, 500). 'free' or '' -> (0, 0)."""
    text = str(text or "")
    if re.search(r"\bfree\b|\bnil\b|open[- ]source", text, re.I) and not re.search(r"\d", text):
        return 0, 0
    nums = [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]
    if not nums:
        return 0, 0
    return min(nums[:2]), max(nums[:2])


def quantity(text):
    n = _number(text)
    return int(n) if n and 0 < n <= 100 else 1


def search_term(item):
    """A short search phrase for a store: brackets and filler removed."""
    text = re.sub(r"\([^)]*\)", " ", str(item))
    text = re.sub(r"\b(optional|any|set of|pack of|piece|pcs?)\b", " ", text, flags=re.I)
    words = re.findall(r"[A-Za-z0-9+.#/-]+", text)
    return " ".join(words[:7]) or str(item)


def links_for(item):
    q = urllib.parse.quote_plus(search_term(item))
    return {name: url.format(q=q) for name, url in STORES}


def parts_list(plan):
    """One row per material: price range per item, quantity, line total, and the store links."""
    rows = []
    for m in plan.get("materials", []):
        low, high = parse_money(m.get("approx_cost_inr"))
        qty = quantity(m.get("quantity"))
        where = str(m.get("where_to_buy", ""))
        free = (low == 0 and high == 0) or bool(re.search(r"free download|open[- ]source", where, re.I))
        rows.append({"item": m["item"], "qty": qty, "unit_low": low, "unit_high": high,
                     "line_low": low * qty, "line_high": high * qty, "free": free,
                     "where": where, "purpose": m.get("purpose", ""), "alternative": m.get("budget_alternative", ""),
                     "live": [], "price_source": "estimate",
                     "links": {} if free else links_for(m["item"])})
    return rows


def totals(rows):
    return {"low": sum(r["line_low"] for r in rows), "high": sum(r["line_high"] for r in rows)}


def money(n):
    return "Rs. {:,.0f}".format(n)


def money_range(low, high):
    return money(low) if low == high else f"{money(low)} to {money(high)}"


def check_budget(total, idea):
    """A warning if the parts list is clearly above what the chosen idea said it would cost. None if fine."""
    est = str((idea or {}).get("estimated_cost_inr", ""))
    lo, hi = parse_money(est)
    if not hi:
        return None
    if total["low"] > hi * 1.25:
        return (f"This parts list adds up to about {money_range(total['low'], total['high'])}, above the idea's estimate "
                f"of {est}. Look at the cheaper options below, share parts with your team, or ask your lab what you can borrow.")
    return None


# ---------------------------------------------------------------------------
# Real shop prices. The plan's prices are only the AI's estimate, so for each part the app also asks the shops that
# publish a product list (Robocraze and ThinkRobotics) what a matching product costs today. A live price replaces
# the estimate; if a shop cannot be reached the estimate stays and the row says so.
# ---------------------------------------------------------------------------
LIVE_SHOPS = [
    ("Robocraze", "https://robocraze.com/search/suggest.json?q={q}&resources[type]=product&resources[limit]=8"),
    ("ThinkRobotics", "https://thinkrobotics.com/search/suggest.json?q={q}&resources[type]=product&resources[limit]=8"),
]
SHOP_HOME = {"Robocraze": "https://robocraze.com", "ThinkRobotics": "https://thinkrobotics.com"}
_FILLER = {"the", "and", "for", "with", "kit", "module", "board", "set", "pack", "piece", "pcs", "new", "buy", "online", "india"}


def _words(text):
    return {w for w in re.findall(r"[a-z0-9]+", str(text).lower()) if w not in _FILLER and (len(w) > 1 or w.isdigit())}


def match_score(item, title):
    """Share of the part's key words found in the product title (0 to 1)."""
    need = _words(search_term(item))
    return len(need & _words(title)) / len(need) if need else 0.0


def parse_suggest(shop, payload):
    """Products from a shop's suggest.json: [{shop, title, price, url, available}]. The two shops use different shapes."""
    out = []
    try:
        if shop == "ThinkRobotics":
            items = payload["resources"]["results"]["products"]
        else:
            items = payload.get("results") or payload.get("products") or []
        for p in items:
            price = _number(p.get("price"))
            if price is None or not p.get("title"):
                continue
            url = str(p.get("url", ""))
            url = SHOP_HOME[shop] + url if url.startswith("/") else url
            out.append({"shop": shop, "title": str(p["title"]), "price": price, "url": url.split("?")[0],
                        "available": p.get("available", True) is not False})
    except (AttributeError, KeyError, TypeError):
        return []
    return out


def fetch_shop(shop, template, item, timeout=6):
    import json
    import urllib.request
    url = template.format(q=urllib.parse.quote(search_term(item)))
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Ideopal student project tool)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return parse_suggest(shop, json.loads(resp.read().decode("utf-8", "replace")))


def best_matches(item, products, min_score=0.6):
    """Cheapest in-stock product per shop among those whose title matches the part well."""
    best = {}
    for p in products:
        if not p["available"] or match_score(item, p["title"]) < min_score:
            continue
        if p["shop"] not in best or p["price"] < best[p["shop"]]["price"]:
            best[p["shop"]] = p
    return list(best.values())


def live_prices(item, fetch=fetch_shop):
    """Matching products for one part from all live shops. A shop that fails is skipped."""
    found = []
    for shop, template in LIVE_SHOPS:
        try:
            found += fetch(shop, template, item)
        except Exception:
            continue
    return best_matches(item, found)


def apply_live(rows, lookup=live_prices, workers=6):
    """Replace estimates by real prices where a good match is found. Adds row['live'] (matched products) and
    row['price_source'] ('live' or 'estimate')."""
    from concurrent.futures import ThreadPoolExecutor
    todo = [r for r in rows if not r["free"]]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(lambda r: lookup(r["item"]), todo))
    for r in rows:
        r.setdefault("live", [])
        r["price_source"] = "estimate"
    for r, found in zip(todo, results):
        if not found:
            continue
        prices = [p["price"] for p in found]
        r["live"] = found
        r["price_source"] = "live"
        r["unit_low"], r["unit_high"] = min(prices), max(prices)
        r["line_low"], r["line_high"] = r["unit_low"] * r["qty"], r["unit_high"] * r["qty"]
    return rows


def budget_limit(idea):
    """The student's chosen budget as a number (its upper figure), or None. 'Rs. 2,000 to 5,000' -> 5000."""
    _, hi = parse_money((idea or {}).get("budget_choice", ""))
    return hi or None


def over_budget(total, idea):
    """Message when even the cheapest total is above the student's chosen budget, else None."""
    limit = budget_limit(idea)
    if limit and total["low"] > limit:
        return (f"Over your budget: the cheapest total at today's shop prices is {money(total['low'])}, but you chose "
                f"{idea.get('budget_choice')}. Use the 'Cheaper option' column, share parts with your team, borrow from your lab, "
                f"or pick a smaller idea.")
    return None


def per_member(total, members):
    members = max(1, int(members))
    return {"low": total["low"] / members, "high": total["high"] / members}


def xlsx_bytes(rows, title, members=1):
    """The buying list as an Excel file with working formulas, store links and a 'bought' column."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = "Parts list"
    ws["A1"] = f"Parts list: {title}"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "Prices are per item: shop prices where found, otherwise estimates. Compare stores before you buy."
    header = ["Item", "Qty", "Price each (low)", "Price each (high)", "Total (low)", "Total (high)", "Used for",
              "Cheaper option"] + [name for name, _ in STORES] + ["Bought?"]
    ws.append([])
    ws.append(header)
    head_row = 4
    fill = PatternFill("solid", fgColor="12203A")
    for c in ws[head_row]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = fill
        c.alignment = Alignment(wrap_text=True, vertical="center")
    first = head_row + 1
    for i, r in enumerate(rows):
        n = first + i
        ws.append([r["item"], r["qty"], r["unit_low"], r["unit_high"], f"=B{n}*C{n}", f"=B{n}*D{n}", r["purpose"],
                   r["alternative"]] + ["" for _ in STORES] + ["Free" if r["free"] else "No"])
        for k, (name, _) in enumerate(STORES):
            col = 9 + k
            if not r["free"]:
                cell = ws.cell(row=n, column=col, value=f"Search {name}")
                cell.hyperlink = r["links"][name]
                cell.font = Font(color="0563C1", underline="single")
    last = first + len(rows) - 1
    tot = last + 1
    ws.cell(row=tot, column=1, value="Total").font = Font(bold=True)
    ws.cell(row=tot, column=5, value=f"=SUM(E{first}:E{last})").font = Font(bold=True)
    ws.cell(row=tot, column=6, value=f"=SUM(F{first}:F{last})").font = Font(bold=True)
    if members > 1:
        ws.cell(row=tot + 1, column=1, value=f"Per member ({members} members)")
        ws.cell(row=tot + 1, column=5, value=f"=E{tot}/{members}")
        ws.cell(row=tot + 1, column=6, value=f"=F{tot}/{members}")
    dv = DataValidation(type="list", formula1='"Yes,No,Free"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"{ws.cell(row=first, column=9 + len(STORES)).coordinate}:{ws.cell(row=last, column=9 + len(STORES)).coordinate}")
    for col, width in zip("ABCDEFGH", (34, 6, 12, 12, 12, 12, 36, 30)):
        ws.column_dimensions[col].width = width
    for k in range(len(STORES) + 1):
        ws.column_dimensions[ws.cell(row=head_row, column=9 + k).column_letter].width = 17
    ws.freeze_panes = ws.cell(row=first, column=2)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
