"""
llm.py - one place that talks to Claude and returns clean JSON.

Every job in the agent (ideas, syllabus, lesson, test, ...) uses ask_json().
It sends the instructions, reads the reply as JSON, checks it with a validator,
and retries once if the reply was badly formed.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request

import config


class NoApiKey(Exception):
    """Raised when no API key is set. The app then falls back to demo data."""


def provider():
    """'gemini' if a Google key is set, 'claude' if a Claude key is set, otherwise None (demo mode)."""
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "claude"
    return None


def has_key():
    return provider() is not None


# Google's free service is sometimes busy (errors 429 and 503) or slow. We wait and try
# again, and if the main model stays busy or slow we try a lighter backup model.
GEMINI_BACKUP_MODEL = "gemini-flash-lite-latest"
BUSY_CODES = (429, 500, 503)


def log(message):
    """Print a timestamped line in the black window, so a slow step can be seen and diagnosed."""
    import sys
    print(f"[ideopal {time.strftime('%H:%M:%S')}] {message}", file=sys.stderr, flush=True)


def _gemini_call(model, system, user, max_tokens, json_mode=True, tools=None, timeout=75, images=None):
    """One request to one Gemini model. Returns the whole reply as a dict."""
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"{model}:generateContent")
    generation = {"maxOutputTokens": max(max_tokens, 8000)}
    if json_mode:
        generation["responseMimeType"] = "application/json"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}] + [
            {"inlineData": {"mimeType": mime, "data": __import__("base64").b64encode(raw).decode("ascii")}}
            for mime, raw in (images or [])]}],
        "generationConfig": generation,
    }
    if tools:
        body["tools"] = tools
    # Gemini "flash" models spend a lot of time thinking before they write. Writing guides, lessons and reports does not
    # need that, and switching it off makes long answers several times faster. Set GEMINI_THINKING=-1 to turn it back on.
    thinking = os.environ.get("GEMINI_THINKING", "0")
    use_thinking_setting = not tools and thinking not in ("", "-1")
    for attempt in range(2):
        if use_thinking_setting and attempt == 0:
            generation["thinkingConfig"] = {"thinkingBudget": int(thinking)}
        else:
            generation.pop("thinkingConfig", None)
        request = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json",
                     "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as reply:
                return json.loads(reply.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code == 400 and use_thinking_setting and attempt == 0:
                continue                       # this model does not accept the thinking setting: ask again without it
            raise


def _text_of(data):
    """Join the text parts of a Gemini reply."""
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        raise ValueError("Google returned an empty reply.")
    return "".join(p.get("text", "") for p in parts)


def _with_deadline(fn, seconds):
    """Run fn() and give up after `seconds` in total. (urllib's timeout only limits each wait, not the whole call.)"""
    import threading
    box = {}

    def work():
        try:
            box["value"] = fn()
        except BaseException as error:          # handed back to the caller below
            box["error"] = error
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    if thread.is_alive():
        raise TimeoutError(f"no answer after {seconds} seconds")
    if "error" in box:
        raise box["error"]
    return box["value"]


# A model that answers "429: quota reached" is left alone for a while, so later calls go straight to a model that works.
_cooldown = {}
SLOW_REST = 240          # seconds a model rests after it was too slow or busy, so the next calls use the backup first


def _cooldown_seconds(detail):
    """How long to leave a model alone after a 429. Uses Google's own retry hint if it gives one."""
    import re
    hint = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', detail)
    if hint:
        return min(max(float(hint.group(1)) + 5, 20), 900)
    return 1800 if "PerDay" in detail or "per day" in detail.lower() else 300


def _models_in_order():
    models = [config.GEMINI_MODEL]
    if GEMINI_BACKUP_MODEL != config.GEMINI_MODEL:
        models.append(GEMINI_BACKUP_MODEL)
    now = time.time()
    ready = [m for m in models if _cooldown.get(m, 0) <= now]
    resting = [m for m in models if m not in ready]
    return ready + resting          # models that are resting are still tried last, in case the limit has lifted


def _gemini_data(system, user, max_tokens, json_mode=True, tools=None, waits=(3, 8, 15), timeout=75,
                 use_backup=True, deadline=None, images=None):
    """Call Gemini. Busy (500/503) answers are retried. A quota (429) answer moves on to the next model at once.

    deadline: stop after this many seconds in total, whatever happens."""
    started = time.time()

    def run():
        models = _models_in_order()
        if not use_backup:
            models = models[:1]
        last = None
        for position, model in enumerate(models):
            has_next = position < len(models) - 1
            busy = 0
            for attempt in range(len(waits) + 1):
                try:
                    reply = _gemini_call(model, system, user, max_tokens, json_mode, tools, timeout, images)
                    log(f"Google ({model}) answered in {time.time() - started:.0f}s")
                    _cooldown.pop(model, None)
                    return reply
                except urllib.error.HTTPError as error:
                    detail = error.read().decode("utf-8", "replace")[:600]
                    last = RuntimeError(f"Google API error {error.code}: {detail[:300]}")
                    if error.code == 429:
                        rest = _cooldown_seconds(detail)
                        _cooldown[model] = time.time() + rest
                        log(f"Google ({model}) says its quota is reached (429). Skipping it for {rest / 60:.0f} min.")
                        break                    # no point retrying: go to the next model now
                    log(f"Google ({model}) said {error.code} (try {attempt + 1})")
                    if error.code not in BUSY_CODES:
                        raise last from error
                    busy += 1
                    if busy >= 2 and has_next:
                        # Busy twice in a row: stop waiting on this model and let the next one answer. Leave it alone
                        # for a few minutes so the following calls do not lose time on it either.
                        _cooldown[model] = time.time() + SLOW_REST
                        log(f"Google ({model}) is busy. Trying {models[position + 1]} and resting it for {SLOW_REST // 60} min.")
                        break
                    if attempt < len(waits):
                        time.sleep(waits[attempt])
                except (TimeoutError, urllib.error.URLError, OSError) as error:
                    # Too slow or the connection dropped: give up on this model, try the next one.
                    last = RuntimeError(f"Google did not answer in time ({error}). Please try again.")
                    log(f"Google ({model}) did not answer: {error}")
                    if has_next:
                        _cooldown[model] = time.time() + SLOW_REST
                    break
        raise last

    if deadline:
        try:
            return _with_deadline(run, deadline)
        except TimeoutError as error:
            raise RuntimeError(f"Google is taking too long ({error}). Please try again in a minute.") from error
    return run()


def ask_text(system, user, max_tokens=3000, json_mode=True):
    """Send one request to whichever model is set up and return its reply as text.

    json_mode=True asks Gemini for JSON. Use json_mode=False for a normal written answer."""
    which = provider()
    if which is None:
        raise NoApiKey()
    if which == "gemini":
        return _text_of(_gemini_data(system, user, max_tokens, json_mode,
                                    timeout=75 if max_tokens <= 6000 else 140,
                                    deadline=max(150, min(300, max_tokens // 50))))
    import anthropic  # imported here so demo mode works even if the package is missing
    response = anthropic.Anthropic().messages.create(
        model=config.MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return response.content[0].text


RESEARCH_SYSTEM = """You are a research assistant for final-year engineering students in India.
Search the web and write short notes (plain text, no JSON). For each useful finding give one line:
what the project or paper did, and its source name. Prefer recent work from IEEE, arXiv,
university projects and GitHub. Do not invent anything you did not find."""


def research(question, max_tokens=2000, error_out=None):
    """Search the web (Google Search through Gemini). Returns (notes, sources).

    sources is a list of {"title", "url"}. If searching is not possible
    (no Google key, quota used up, network problem) it returns ("", []) and the app carries on.
    If you pass a list as error_out, the reason for a failure is added to it."""
    def fail(reason):
        if error_out is not None:
            error_out.append(reason)
        return "", []

    if provider() != "gemini":
        return fail("no Google key is set")
    try:
        # Web research is a bonus, never a reason to wait: one quick try, at most 40 seconds in total.
        data = _gemini_data(RESEARCH_SYSTEM, question, max_tokens, json_mode=False,
                            tools=[{"google_search": {}}], waits=(), timeout=35, use_backup=True, deadline=45)
        notes = _text_of(data)
    except Exception as error:
        return fail(str(error)[:300])
    if not notes.strip():
        return fail("Google Search returned no notes")
    sources, seen = [], set()
    try:
        chunks = data["candidates"][0]["groundingMetadata"]["groundingChunks"]
    except (KeyError, IndexError, TypeError):
        chunks = []
    for chunk in chunks:
        web = chunk.get("web") or {}
        url = web.get("uri")
        if url and url not in seen:
            seen.add(url)
            sources.append({"title": web.get("title") or url, "url": url})
    return notes, sources


def extract_json(text):
    """Pull the JSON out of the model's reply (models sometimes wrap it in ``` fences)."""
    text = text.strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("The reply did not contain JSON.")
    body = text[start:end + 1]
    try:
        return json.loads(body, strict=False)
    except ValueError as first:
        # Models sometimes leave a trailing comma, a // comment or an unquoted key. Repair those and try again.
        fixed = re.sub(r"^\s*//.*$", "", body, flags=re.M)
        fixed = re.sub(r",\s*([}\]])", r"\1", fixed)
        fixed = re.sub(r"([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:", r'\1"\2":', fixed)
        try:
            return json.loads(fixed, strict=False)
        except ValueError:
            raise first


def ask_json(system, user, validate, max_tokens=3000, retries=1):
    """Ask the model (Claude or Gemini) and return validated JSON.

    validate(data) must return the cleaned data, or raise ValueError if the data is wrong.
    """
    if not has_key():
        raise NoApiKey()
    last_error = None
    for attempt in range(retries + 1):
        # On a retry, tell the model what was wrong with its last reply, so it can fix exactly that.
        note = (f"\n\nYour previous reply was rejected: {str(last_error)[:300]}. "
                "Fix this and return the complete JSON again.") if last_error else ""
        text = ask_text(system, user + note, max_tokens)
        try:
            return validate(extract_json(text))
        except (ValueError, KeyError, TypeError) as error:  # json errors are ValueErrors
            last_error = error
    raise ValueError(f"The model's reply could not be used: {last_error}")


def ask_vision_json(system, user, images, validate, max_tokens=1500):
    """Like ask_json, but the model also looks at pictures: images = [(mime type, raw bytes), ...].
    Only Google Gemini is wired for pictures. Anything else raises NoApiKey, and the caller carries on without it."""
    if provider() != "gemini":
        raise NoApiKey()
    last = None
    for _ in range(2):
        text = _text_of(_gemini_data(system, user, max_tokens, True, deadline=60, images=images, waits=(3,)))
        try:
            return validate(extract_json(text))
        except (ValueError, KeyError, TypeError) as error:
            last = error
    raise ValueError(f"The model's reply could not be used: {last}")
