"""
progress.py - the unlock rule.

Topic 1 is always open. Topic k opens only after topic k-1 has been passed.
The project plan (Stage 3) opens only after every topic is passed.
"""

import db


def topic_status(student_id, track, syllabus):
    stats = db.topic_stats(student_id, track)
    status = []
    previous_passed = True
    for topic in syllabus["topics"]:
        s = stats.get(topic["id"], {"best": None, "attempts": 0, "passed": False})
        status.append({
            "id": topic["id"],
            "title": topic["title"],
            "unlocked": previous_passed,
            "passed": s["passed"],
            "best": s["best"],
            "attempts": s["attempts"],
        })
        previous_passed = s["passed"]
    return status


def all_passed(status):
    return len(status) > 0 and all(t["passed"] for t in status)
