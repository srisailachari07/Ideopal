"""
examguard.py - the exam lock-down, as a small custom Streamlit component.

The browser code is in exam_guard_component/index.html. It needs no plugin and no extra install.
guard(...) draws nothing itself. It switches the protections on and returns the latest event
(for example {"type": "tab_hidden", "violations": 2, "blocked": 1, "seq": 5}), or None if nothing has happened.
"""

from pathlib import Path

import streamlit.components.v1 as components

_component = components.declare_component("pmai_exam_guard",
                                          path=str(Path(__file__).parent / "exam_guard_component"))


def guard(name, roll, token, seconds_left, violations, max_violations, require_fullscreen=True):
    return _component(name=name, roll=roll, token=token, seconds_left=int(seconds_left),
                      violations=int(violations), max_violations=int(max_violations),
                      require_fullscreen=bool(require_fullscreen), key=f"guard_{token}", default=None)
