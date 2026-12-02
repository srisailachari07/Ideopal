import io
import json
import os

import llm


class _Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fake_urlopen(captured, text):
    def fake(request, timeout=0):
        captured["url"] = request.full_url
        captured["key"] = request.get_header("X-goog-api-key")
        captured["body"] = json.loads(request.data.decode("utf-8"))
        data = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        return _Reply(json.dumps(data).encode("utf-8"))
    return fake


def test_gemini_key_is_used_when_set(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ignored")
    seen = {}
    monkeypatch.setattr(llm.urllib.request, "urlopen", _fake_urlopen(seen, '{"a": 1}'))
    assert llm.provider() == "gemini"
    assert llm.ask_json("sys", "hi", lambda d: d) == {"a": 1}
    assert seen["key"] == "g-test"
    assert "generativelanguage.googleapis.com" in seen["url"]
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "sys"


def test_key_file_with_hidden_mark_is_read(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    (tmp_path / "gemini_key.txt").write_bytes(b"\xef\xbb\xbf\"AIza-test\"\r\n")
    config._load_api_key()
    assert os.environ["GEMINI_API_KEY"] == "AIza-test"
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def test_busy_google_is_retried_then_backup_model(monkeypatch):
    import urllib.error
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def fake(request, timeout=0):
        calls.append(request.full_url)
        if "flash-lite" not in request.full_url:
            raise urllib.error.HTTPError(request.full_url, 503, "busy", {}, io.BytesIO(b"busy"))
        data = {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}
        return _Reply(json.dumps(data).encode("utf-8"))

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.ask_json("s", "u", lambda d: d) == {"ok": True}
    assert len(calls) == 3  # 2 busy answers on the main model, then the backup model worked


def test_a_busy_model_rests_so_the_next_call_goes_straight_to_the_backup(monkeypatch):
    import urllib.error
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def fake(request, timeout=0):
        calls.append(request.full_url)
        if "flash-lite" not in request.full_url:
            raise urllib.error.HTTPError(request.full_url, 503, "busy", {}, io.BytesIO(b"busy"))
        return _Reply(json.dumps({"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}).encode("utf-8"))

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    llm.ask_json("s", "u", lambda d: d)
    calls.clear()
    assert llm.ask_json("s", "u", lambda d: d) == {"ok": True}
    assert len(calls) == 1 and "flash-lite" in calls[0]          # the second call did not waste time on the busy model


def test_a_timeout_rests_the_model_and_uses_the_backup(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    calls = []

    def fake(request, timeout=0):
        calls.append(request.full_url)
        if "flash-lite" not in request.full_url:
            raise TimeoutError("The read operation timed out")
        return _Reply(json.dumps({"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}).encode("utf-8"))

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.ask_json("s", "u", lambda d: d) == {"ok": True}
    assert llm._cooldown.get("gemini-flash-latest", 0) > llm.time.time()
    calls.clear()
    llm.ask_json("s", "u", lambda d: d)
    assert len(calls) == 1


def test_other_google_errors_are_not_retried(monkeypatch):
    import urllib.error
    import pytest
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def fake(request, timeout=0):
        calls.append(1)
        raise urllib.error.HTTPError(request.full_url, 404, "nf", {}, io.BytesIO(b"model not found"))

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    with pytest.raises(RuntimeError, match="404"):
        llm.ask_json("s", "u", lambda d: d)
    assert len(calls) == 1


def test_slow_model_falls_back_to_backup(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    calls = []

    def fake(request, timeout=0):
        calls.append(request.full_url)
        if "flash-lite" not in request.full_url:
            raise TimeoutError("The read operation timed out")
        data = {"candidates": [{"content": {"parts": [{"text": '{"ok": 1}'}]}}]}
        return _Reply(json.dumps(data).encode("utf-8"))

    monkeypatch.setattr(llm.urllib.request, "urlopen", fake)
    assert llm.ask_json("s", "u", lambda d: d) == {"ok": 1}
    assert len(calls) == 2


# ---- slow or busy Google must never leave the student waiting for minutes ---------------------------------
def test_deadline_stops_a_call_that_never_answers():
    import time
    import pytest
    import llm
    t = time.time()
    with pytest.raises(TimeoutError):
        llm._with_deadline(lambda: time.sleep(5), 0.3)
    assert time.time() - t < 2


def test_gemini_data_gives_up_at_the_deadline(monkeypatch):
    import time
    import pytest
    import llm
    monkeypatch.setattr(llm, "_gemini_call", lambda *a, **k: time.sleep(5))
    t = time.time()
    with pytest.raises(RuntimeError, match="taking too long"):
        llm._gemini_data("s", "u", 100, deadline=0.3)
    assert time.time() - t < 2


def test_research_returns_quickly_when_every_model_is_over_quota(monkeypatch):
    import time
    import urllib.error
    import io
    import llm
    calls = []

    def busy(model, *a, **k):
        calls.append(model)
        raise urllib.error.HTTPError("u", 429, "busy", {}, io.BytesIO(b"quota"))
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(llm, "_gemini_call", busy)
    t = time.time()
    errors = []
    assert llm.research("q", error_out=errors) == ("", [])
    assert time.time() - t < 3                     # no 3 + 8 + 15 second waits, no second model
    assert len(calls) == 2 and "429" in errors[0]          # one quick try per model, no waiting


def test_web_search_survives_one_site_failing(monkeypatch):
    import websearch
    monkeypatch.setattr(websearch, "arxiv_search", lambda topic: (_ for _ in ()).throw(OSError("blocked")))
    monkeypatch.setattr(websearch, "github_search", lambda topic: [{"title": "a/b", "summary": "s", "url": "u",
                                                                    "year": "2026", "source": "GitHub"}])
    notes, sources, errors = websearch.search("IoT")
    assert "a/b" in notes and len(sources) == 1 and "arXiv" in errors[0]


def test_a_model_over_quota_is_skipped_straight_away_and_remembered(monkeypatch):
    import io, json, time, urllib.error
    import llm
    seen = []

    def fake(model, *a, **k):
        seen.append(model)
        if model == llm.config.GEMINI_MODEL:
            raise urllib.error.HTTPError("u", 429, "q", {}, io.BytesIO(b'{"error":{"details":[{"retryDelay":"37s"}]}}'))
        return {"candidates": [{"content": {"parts": [{"text": '{"ok": 1}'}]}}]}
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(llm, "_gemini_call", fake)
    t = time.time()
    assert llm.ask_text("s", "u") == '{"ok": 1}'
    assert time.time() - t < 2                                  # not 29 seconds of pointless retries
    assert seen == [llm.config.GEMINI_MODEL, llm.GEMINI_BACKUP_MODEL]
    assert 30 < llm._cooldown[llm.config.GEMINI_MODEL] - time.time() < 50      # Google's 37 s hint, plus a margin
    seen.clear()
    assert llm.ask_text("s", "u") == '{"ok": 1}'
    assert seen == [llm.GEMINI_BACKUP_MODEL]                   # the blocked model is not even tried this time


def test_a_busy_503_is_still_retried_on_the_same_model(monkeypatch):
    import io, urllib.error
    import llm
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)
    n = {"c": 0}

    def fake(model, *a, **k):
        n["c"] += 1
        if n["c"] < 3:
            raise urllib.error.HTTPError("u", 503, "busy", {}, io.BytesIO(b"busy"))
        return {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(llm, "_gemini_call", fake)
    assert llm.ask_text("s", "u") == "{}" and n["c"] == 3
