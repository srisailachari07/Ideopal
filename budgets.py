"""
budgets.py - budget choices that make sense for the domain a student picks.

A software project can cost nothing, an electronics project costs a few thousand rupees,
and a mechanical or civil project costs much more. So the choices change with the domain.
"""

SOFTWARE_WORDS = ("machine learning", "deep learning", "vision", "language", "generative", "data", "analytics",
                  "cyber", "security", "blockchain", "cloud", "web", "software", "simulation", "signal processing",
                  "image processing", "image and video", "speech", "vlsi", "bioinformatics", "reinforcement", "explainable", "recommender",
                  "devops", "mobile app", "database")
HARDWARE_WORDS = ("iot", "internet of things", "embedded", "robot", "drone", "sensor", "hardware", "edge", "wearable", "device")
SOFTWARE_BRANCHES = ("CSE",)
HEAVY_BRANCHES = ("Mechanical", "Civil", "Chemical", "Agricultural")

OPTIONS = {
    "software": ["Software only (free tools)", "Up to Rs. 2,000 (cloud, hosting or a small kit)",
                 "Rs. 2,000 to Rs. 5,000", "Rs. 5,000 to Rs. 10,000", "No limit"],
    "electronics": ["Under Rs. 2,000", "Rs. 2,000 to Rs. 5,000", "Rs. 5,000 to Rs. 10,000",
                    "Rs. 10,000 to Rs. 25,000", "Above Rs. 25,000", "Software only (free tools)"],
    "heavy": ["Under Rs. 5,000", "Rs. 5,000 to Rs. 15,000", "Rs. 15,000 to Rs. 40,000",
              "Rs. 40,000 to Rs. 1,00,000", "Above Rs. 1,00,000", "Simulation or design only (free software)"],
}
DEFAULT_CHOICE = {"software": 0, "electronics": 1, "heavy": 1}


def kind_of(branch, domain):
    """'software', 'electronics' or 'heavy' (mechanical, civil, chemical and similar)."""
    name = (domain or "").lower()
    if any(branch.startswith(b) for b in HEAVY_BRANCHES):
        return "heavy"
    hardware = any(w in name for w in HARDWARE_WORDS)
    if any(branch.startswith(b) for b in SOFTWARE_BRANCHES):
        return "electronics" if hardware else "software"
    if not hardware and any(w in name for w in SOFTWARE_WORDS):
        return "software"
    return "electronics"


OPTIONS_MINOR = {
    "software": ["Software only (free tools)", "Up to Rs. 500", "Up to Rs. 1,500"],
    "electronics": ["Under Rs. 1,000", "Rs. 1,000 to Rs. 2,500", "Rs. 2,500 to Rs. 5,000", "Software only (free tools)"],
    "heavy": ["Under Rs. 2,000", "Rs. 2,000 to Rs. 5,000", "Rs. 5,000 to Rs. 10,000", "Simulation or design only (free software)"],
}


def budget_options(branch, domain, category="major"):
    """Return (kind, choices, index of the sensible default). A minor project is small, so its budgets are smaller."""
    kind = kind_of(branch, domain)
    if category == "minor":
        return kind, OPTIONS_MINOR[kind], 0 if kind != "electronics" else 1
    return kind, OPTIONS[kind], DEFAULT_CHOICE[kind]


STYLES = ["A mix of both", "Brand-new and innovative", "Simple and safe to finish"]
STYLE_NOTES = {
    "Brand-new and innovative": "Prefer ideas that are new and different from common final-year projects, "
                                "even if they are a little harder.",
    "Simple and safe to finish": "Prefer simpler ideas that a team can finish with certainty, using easy-to-find parts.",
}
