"""
check_google.py - finds out WHICH Google step is slow or failing.

Run:  python check_google.py
It times three things: a tiny question, a web-search question, and a short idea request.
"""
import time

import config
import llm

print("Key found:", bool(llm.has_key()), "| model:", config.GEMINI_MODEL)
if not llm.has_key():
    raise SystemExit("No Google key found. Put it in gemini_key.txt first.")


def timed(name, fn):
    start = time.time()
    try:
        out = fn()
        print(f"OK     {name}: {time.time() - start:.1f} s  {str(out)[:70]!r}")
    except Exception as error:
        print(f"FAILED {name} after {time.time() - start:.1f} s: {str(error)[:250]}")


timed("1. tiny question", lambda: llm.ask_text("Reply in JSON.", 'Return {"hello": "hi"}', 200))
errors = []
timed("2. web search through Google", lambda: (llm.research("Name two recent IoT final-year projects", error_out=errors), errors))
timed("3. five-line answer", lambda: llm.ask_text("Answer in plain text.", "List 5 IoT project titles, one per line.",
                                                    800, json_mode=False))
print("\nA 429 means Google's free quota for that model is used up for now. The app skips such a model on its own "
      "and uses the lighter backup model, so you no longer wait. Quota resets daily (about 1:30 pm India time) "
      "and per minute.")
