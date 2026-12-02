"""Tests for the themed front end (ui.py): header, dashboard pieces, palettes and the small theme script."""
import json
import shutil
import subprocess

import pytest

import ui


def test_palettes_have_the_same_keys_and_live_colours():
    assert set(ui.PALETTES["light"]) == set(ui.PALETTES["dark"])
    for key in ("accent2", "glow", "glass", "aur1", "aur2", "aur3", "btn_from", "btn_to", "on_grad", "ring"):
        assert key in ui.PALETTES["light"] and key in ui.PALETTES["dark"]
    css = ui.stylesheet()
    assert 'data-pm="dark"' in css
    for moving in ("#pm-bg", "backdrop-filter", "perspective", "translateY", "translateX", "@keyframes", "--mx"):
        assert moving not in css, moving        # nothing moves, glows after the cursor or blurs while scrolling


def test_page_header_escapes_and_shows_the_stage():
    h = ui.page_header("A <b>bold</b> title", "topics")
    assert "<b>bold</b>" not in h and "&lt;b&gt;" in h
    assert "Stage 2" in h and 'class="now"' in h and 'class="done"' in h      # Idea is done, Foundations is now
    assert "pm-steps" not in ui.page_header("Team project", "team")            # no stage chips outside the journey


def test_ring_is_clamped_and_animated():
    assert "100%" in ui.ring_html(250) and "0%" in ui.ring_html(-5)
    assert "stroke-dashoffset" in ui.ring_html(40)


def test_dashboard_pieces_escape_text():
    assert "&lt;script&gt;" in ui.tiles_html([("<script>", "1/5", "x")])
    assert "&lt;i&gt;" in ui.profile_html("<i>Ann</i> Bob", "R1")
    assert ">AB<" in ui.profile_html("Ann Bob", "R1")
    assert "Welcome, Ann" in ui.dash_header("Ann", 40, "Next: go")


def test_landing_pieces_render():
    for part in (ui.stats_html(), ui.flow_html(), ui.features_html(), ui.code_window_html()):
        assert "pm-reveal" not in part and "data-count" not in part      # no hidden-until-scrolled content
    assert ui.stats_html().count('class="pm-stat"') == 4 and ui.flow_html().count('class="n"') == 5


def test_loader_embeds_the_theme_script_safely():
    loader = ui.LOADER % json.dumps(ui.THEME_JS)
    assert "pm-theme-js" in loader and loader.count("</script>") == 1      # the script must not close the tag early


def test_theme_script_draws_and_tracks_nothing():
    for word in ("canvas", "pointermove", "mousemove", "requestAnimationFrame", "scroll"):
        assert word not in ui.THEME_JS.replace("__pmLive", ""), word


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_theme_script_is_valid_javascript(tmp_path):
    f = tmp_path / "theme.js"
    f.write_text(ui.THEME_JS)
    r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
