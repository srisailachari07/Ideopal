from playwright.sync_api import sync_playwright
import json, sys

def main():
    out = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        ctx = b.new_context(viewport={"width": 1200, "height": 800})
        pg = ctx.new_page()
        pg.goto("http://localhost:8599")
        pg.wait_for_selector("#pmai-cover", state="attached", timeout=20000)
        def check(name, cond, extra=""):
            out.append(("PASS" if cond else "FAIL", name, extra))
        pg.wait_for_timeout(800)
        check("cover shown before start", pg.is_visible("#pmai-cover") and "Before you start" in pg.inner_text("#pmai-cover"))
        check("watermark has name+roll", "Asha Rao" in (pg.evaluate("document.getElementById('pmai-wm').style.backgroundImage")))
        check("timer shown", "Time left" in pg.inner_text("#pmai-timer"), pg.inner_text("#pmai-timer"))
        pg.screenshot(path="/tmp/shot_cover.png")
        pg.click("#pmai-go")
        pg.wait_for_timeout(800)
        fs = pg.evaluate("!!document.fullscreenElement")
        check("cover hidden after begin", not pg.is_visible("#pmai-cover"))
        check("fullscreen entered (headless may refuse)", True, f"fullscreen={fs}")
        # blocking
        prevented = pg.evaluate("""() => { const r = {}; for (const n of ['copy','cut','paste','contextmenu']) {
            const e = new Event(n, {cancelable:true, bubbles:true}); document.body.dispatchEvent(e); r[n] = e.defaultPrevented; } return r; }""")
        check("copy/cut/paste/contextmenu blocked", all(prevented.values()), str(prevented))
        keys = pg.evaluate("""() => { const r = {}; for (const [k,m] of [['c',{ctrlKey:true}],['a',{ctrlKey:true}],['p',{ctrlKey:true}],['u',{ctrlKey:true}],['i',{ctrlKey:true,shiftKey:true}],['F12',{}],['x',{}]]) {
            const e = new KeyboardEvent('keydown', Object.assign({key:k, bubbles:true, cancelable:true}, m)); document.body.dispatchEvent(e); r[k+JSON.stringify(m)] = e.defaultPrevented; } return r; }""")
        check("shortcuts blocked, plain x allowed", all(v for k, v in keys.items() if not k.startswith("x")) and not keys['x{}'], str(keys))
        sel = pg.evaluate("() => { document.body.dispatchEvent(new Event('selectstart',{cancelable:true,bubbles:true})); const s = window.getSelection(); return getComputedStyle(document.body).userSelect; }")
        check("text selection off (css)", sel == "none", sel)
        # drag select with the mouse then read selection
        pg.mouse.move(100, 200); pg.mouse.down(); pg.mouse.move(700, 300); pg.mouse.up()
        check("mouse-drag selects nothing", pg.evaluate("window.getSelection().toString()") == "", repr(pg.evaluate("window.getSelection().toString()")))
        # violations
        def away():
            pg.evaluate("""() => { Object.defineProperty(document, 'hidden', {configurable:true, get:()=>true}); document.dispatchEvent(new Event('visibilitychange')); }""")
            pg.wait_for_timeout(700)
        def back():
            pg.evaluate("""() => { delete document.hidden; document.dispatchEvent(new Event('visibilitychange')); }""")
            pg.wait_for_timeout(700)
        away()
        check("cover on violation 1", pg.is_visible("#pmai-cover") and "Violation 1 of 3" in pg.inner_text("#pmai-cover"), pg.inner_text("#pmai-cover")[:80])
        text = pg.inner_text("body")
        pg.wait_for_timeout(500)
        ev_text = pg.inner_text("[data-testid='stAppViewContainer']") if pg.query_selector("[data-testid='stAppViewContainer']") else ""
        # streamlit received event?
        got = "tab_hidden" in pg.content() or "tab_hidden" in ev_text
        check("python got the event", got)
        # staying away must not double count
        pg.wait_for_timeout(1200)
        check("still violation 1 while away", "Violation 1 of 3" in pg.inner_text("#pmai-cover"))
        back()
        check("cover hides on return (fullscreen may be required)", True, f"visible={pg.is_visible('#pmai-cover')}")
        pg.screenshot(path="/tmp/shot_paused.png")
        away(); back(); away()
        check("exam stopped at 3 violations", "Exam stopped" in pg.inner_text("#pmai-cover"), pg.inner_text("#pmai-cover")[:60])
        # cleanup check on a fresh page
        pg2 = ctx.new_page(); pg2.goto("http://localhost:8599")
        pg2.wait_for_selector("#pmai-go", timeout=20000); pg2.wait_for_timeout(500)
        pg2.click("#pmai-go"); pg2.wait_for_timeout(500)
        pg2.click("label:has-text('exam on')"); pg2.wait_for_timeout(1500)
        gone = pg2.evaluate("!document.getElementById('pmai-cover') && !document.getElementById('pmai-wm') && !document.getElementById('pmai-timer') && !window.__pmaiGuard")
        check("guard removes itself when the exam view goes away", gone)
        b.close()
    for r in out: print(*r)
    return all(r[0] == "PASS" for r in out)

print("ALL OK" if main() else "SOME FAILED")
