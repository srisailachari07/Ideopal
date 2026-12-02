"""
ui.py - the look of Ideopal: light and dark palettes, the shared stylesheet, the hero artwork and the landing page.

The colours live in one place (PALETTES). Streamlit's own widgets get the same colours from .streamlit/config.toml
([theme.light] and [theme.dark]), so the page, the inputs and the sidebar always agree. The app follows the
computer's light/dark setting, and the student can switch it in the browser menu (Settings > Theme).
"""
import html
import random

import streamlit as st

PALETTES = {
    "light": {
        "bg": "#F4F7FB", "panel": "#FFFFFF", "card": "#FFFFFF", "ink": "#0B1424", "slate": "#5A6578", "rule": "#E1E7EF",
        "accent": "#0E8F95", "accent_d": "#0A6D72", "accent2": "#2B6FE0", "on_accent": "#FFFFFF", "accent_soft": "#E2F4F5",
        "btn": "#0B1424", "on_btn": "#FFFFFF", "btn_from": "#0A7F85", "btn_to": "#2563D9", "on_grad": "#FFFFFF",
        "ring": "rgba(14,143,149,.28)", "glow": "rgba(14,143,149,.14)", "glass": "rgba(255,255,255,.88)",
        "aur1": "rgba(53,201,176,.20)", "aur2": "rgba(107,124,255,.16)", "aur3": "rgba(245,165,36,.11)",
        "ok_bg": "#DDF3EA", "ok_fg": "#0B6B4F", "open_bg": "#E3EBFD", "open_fg": "#1E3F9A", "lock_bg": "#EDF0F4",
        "lock_fg": "#566277", "warn_bg": "#FCEFD2", "warn_fg": "#8A5200", "badge_bg": "#EAF0F7",
        "code_bg": "#0E1726", "code_fg": "#E6EDF7", "dot_op": "1",
        "shadow": "0 1px 2px rgba(14,23,38,.05), 0 10px 28px rgba(14,23,38,.07)",
    },
    "dark": {
        "bg": "#090E1C", "panel": "#0F1628", "card": "#121A2F", "ink": "#E8EDF7", "slate": "#9BA8BE", "rule": "#25304A",
        "accent": "#3CCBC2", "accent_d": "#6FE0D8", "accent2": "#7FA2FF", "on_accent": "#052124", "accent_soft": "#12303A",
        "btn": "#E8EDF7", "on_btn": "#0B1222", "btn_from": "#3CCBC2", "btn_to": "#7FA2FF", "on_grad": "#06222A",
        "ring": "rgba(60,203,194,.38)", "glow": "rgba(60,203,194,.15)", "glass": "rgba(18,26,47,.82)",
        "aur1": "rgba(60,203,194,.20)", "aur2": "rgba(107,124,255,.24)", "aur3": "rgba(240,85,107,.12)",
        "ok_bg": "#12362D", "ok_fg": "#7FE3BE", "open_bg": "#18284F", "open_fg": "#9DB8FF", "lock_bg": "#1A233B",
        "lock_fg": "#9BA8BE", "warn_bg": "#3A2C10", "warn_fg": "#F3C26B", "badge_bg": "#18233C",
        "code_bg": "#050914", "code_fg": "#DCE6F5", "dot_op": ".9",
        "shadow": "0 1px 2px rgba(0,0,0,.4), 0 12px 32px rgba(0,0,0,.38)",
    },
}


def theme_name():
    """'light' or 'dark', as chosen in the browser menu or by the computer."""
    try:
        t = st.context.theme.type
        return t if t in PALETTES else "light"
    except Exception:
        return "light"


BASE_CSS = r"""
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,600;12..96,700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');
html,body,[class*="css"],.stApp,button,input,textarea,select{font-family:'IBM Plex Sans',system-ui,-apple-system,'Segoe UI',sans-serif!important}
.stApp{color:var(--ink);line-height:1.55}
.block-container{padding-top:2rem;max-width:1180px}
h1,h2,h3,h4,h5{color:var(--ink);letter-spacing:-.02em;font-weight:600;font-family:'Bricolage Grotesque','IBM Plex Sans',sans-serif!important}
h1{font-size:2.15rem;margin-bottom:.4rem}
h3{font-size:1.15rem!important;margin-top:.2rem}
p,li{max-width:80ch}
a{color:var(--accent_d)}
[data-testid="stCaptionContainer"],[data-testid="stCaptionContainer"] *,.stCaption{color:var(--slate)!important;opacity:1!important}
header[data-testid="stHeader"]{background:transparent}
footer{visibility:hidden}
::selection{background:var(--ring)}
::-webkit-scrollbar{width:10px;height:10px}::-webkit-scrollbar-thumb{background:var(--rule);border-radius:8px;border:2px solid transparent;background-clip:content-box}
::-webkit-scrollbar-thumb:hover{background:var(--accent);background-clip:content-box;border:2px solid transparent}

/* ---------- calm background: fixed colours, nothing moves ---------- */
.stApp{background-image:radial-gradient(900px 520px at 88% -6%,var(--aur1),transparent 70%),radial-gradient(820px 520px at -4% 104%,var(--aur2),transparent 70%)}

/* ---------- cards ---------- */
div[data-testid="stVerticalBlockBorderWrapper"]{background:var(--glass);
  border:1px solid var(--rule);border-radius:18px;box-shadow:var(--shadow);transition:border-color .25s,box-shadow .25s,transform .25s}
div[data-testid="stVerticalBlockBorderWrapper"]:hover{border-color:color-mix(in srgb,var(--accent) 55%,var(--rule))}

/* ---------- buttons ---------- */
.stButton>button,.stDownloadButton>button,.stFormSubmitButton>button{border-radius:999px;font-weight:500;min-height:2.65rem;padding:0 1.25rem;position:relative;overflow:hidden;
  border:1px solid var(--rule);background:var(--glass);color:var(--ink);box-shadow:none;
  transition:box-shadow .15s,border-color .15s,background .15s,color .15s}
.stButton>button:hover,.stDownloadButton>button:hover,.stFormSubmitButton>button:hover{border-color:var(--accent);color:var(--accent_d);box-shadow:var(--shadow)}
.stButton>button[kind^="primary"],.stDownloadButton>button[kind^="primary"],.stFormSubmitButton>button[kind^="primary"]{
  background:linear-gradient(120deg,var(--btn_from),var(--btn_to));border-color:transparent;color:var(--on_grad);font-weight:600;
  box-shadow:0 6px 18px -6px var(--ring)}
.stButton>button[kind^="primary"]:hover,.stDownloadButton>button[kind^="primary"]:hover,.stFormSubmitButton>button[kind^="primary"]:hover{
  filter:brightness(1.07);color:var(--on_grad);border-color:transparent;box-shadow:0 10px 24px -8px var(--ring)}
.stButton>button[kind^="primary"] p,.stFormSubmitButton>button[kind^="primary"] p,.stDownloadButton>button[kind^="primary"] p{color:inherit}
.stButton>button:focus-visible,input:focus-visible,textarea:focus-visible{outline:2px solid var(--accent)!important;outline-offset:2px}
.stButton>button:disabled{opacity:.45;transform:none;box-shadow:none}

/* ---------- inputs, tabs, expanders, alerts, code ---------- */
input,textarea,[data-baseweb="select"]>div,[data-baseweb="input"],[data-baseweb="base-input"]{border-radius:12px!important}
[data-baseweb="input"],[data-baseweb="select"]>div,[data-baseweb="textarea"]{border:1px solid var(--rule)!important;transition:border-color .18s,box-shadow .18s}
[data-baseweb="input"]:focus-within,[data-baseweb="select"]>div:focus-within,[data-baseweb="textarea"]:focus-within{border-color:var(--accent)!important;box-shadow:0 0 0 4px var(--ring)}
button[data-baseweb="tab"]{font-weight:500;transition:color .15s}
button[data-baseweb="tab"][aria-selected="true"]{color:var(--accent_d)}
[data-baseweb="tab-highlight"]{background:linear-gradient(90deg,var(--btn_from),var(--btn_to))!important;height:3px!important;border-radius:3px}
[data-baseweb="tab-border"]{background:var(--rule)!important}
[data-testid="stExpander"] details{border:1px solid var(--rule)!important;border-radius:14px!important;background:var(--glass);transition:border-color .2s}
[data-testid="stExpander"] details:hover{border-color:color-mix(in srgb,var(--accent) 50%,var(--rule))!important}
[data-testid="stExpander"] summary:hover{color:var(--accent_d)}
[data-testid="stAlert"]{border-radius:14px;border:1px solid var(--rule)}
[data-testid="stCode"] pre,[data-testid="stCode"]>div{border-radius:14px}
[data-testid="stProgress"] [role="progressbar"]>div>div{background:linear-gradient(90deg,var(--btn_from),var(--btn_to))!important;border-radius:999px}
[data-testid="stRadio"] [role="radiogroup"] label{padding:.55rem .85rem;border:1px solid var(--rule);border-radius:12px;margin-bottom:.4rem;background:var(--glass);
  transition:border-color .15s,background .15s;width:100%}
[data-testid="stRadio"] [role="radiogroup"] label:hover{border-color:var(--accent)}
[data-testid="stRadio"] [role="radiogroup"] label:has(input:checked){border-color:var(--accent);background:var(--accent_soft)}
[data-testid="stDataFrame"]{border-radius:14px;overflow:hidden;border:1px solid var(--rule)}
[data-testid="stImage"] img{border-radius:12px}

/* ---------- sidebar ---------- */
[data-testid="stSidebar"]{background:var(--glass);border-right:1px solid var(--rule)}
[data-testid="stSidebar"] hr{border-color:var(--rule)}
[data-testid="stSidebar"] .stButton>button{width:100%;justify-content:flex-start;text-align:left;background:transparent;border:0;box-shadow:none;
  border-left:3px solid transparent;border-radius:12px;padding:.5rem .9rem;color:var(--ink);font-weight:500;min-height:2.5rem}
[data-testid="stSidebar"] .stButton>button:hover{background:var(--accent_soft);color:var(--accent_d);box-shadow:none}
[data-testid="stSidebar"] [data-testid="stElementContainer"],[data-testid="stSidebar"] .stButton,[data-testid="stSidebar"] .stButton>button{width:100%!important}
[data-testid="stSidebar"] .stButton>button:disabled{opacity:.4}
[data-testid="stSidebar"] .stButton>button p{margin:0;text-align:left!important}
[data-testid="stSidebar"] .stButton>button{justify-content:flex-start!important}
[data-testid="stSidebar"] .stButton>button>div{justify-content:flex-start!important;width:100%;gap:.55rem}
[data-testid="stSidebar"] [data-testid="stElementContainer"]{animation:none}
[data-testid="stSidebar"] [data-testid="stExpander"] details{background:var(--card);border-radius:12px}
[data-testid="stSidebar"] [data-testid="stExpander"] summary,[data-testid="stSidebar"] [data-testid="stExpander"] summary *{color:var(--ink)!important;opacity:1!important}
.pm-me{display:flex;align-items:center;gap:.75rem;padding:.7rem .75rem;border:1px solid var(--rule);border-radius:14px;background:var(--card);margin:.2rem 0 .5rem}
.pm-av{flex:0 0 40px;width:40px;height:40px;border-radius:12px;display:flex;align-items:center;justify-content:center;font:700 .95rem 'Bricolage Grotesque',sans-serif;
  color:var(--on_grad);background:linear-gradient(135deg,var(--btn_from),var(--btn_to))}
.pm-me .who{min-width:0;line-height:1.25}
.pm-me b{display:block;font-weight:600;font-size:.93rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pm-me small{color:var(--slate);font-size:.78rem;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pm-theme-hint{font-size:.78rem;color:var(--slate);margin:.2rem 0 0}
.pm-sr{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.pm-badge{display:inline-block;padding:2px 11px;border-radius:999px;font-size:.82rem;margin:0 6px 6px 0;background:var(--badge_bg);color:var(--ink);border:1px solid var(--rule)}
.pm-status{display:inline-block;padding:1px 10px;border-radius:999px;font-size:.78rem;font-weight:600;margin-bottom:.2rem}
.pm-ok{background:var(--ok_bg);color:var(--ok_fg)}.pm-open{background:var(--open_bg);color:var(--open_fg)}.pm-lock{background:var(--lock_bg);color:var(--lock_fg)}
.pm-warn{background:var(--warn_bg);color:var(--warn_fg)}
.pm-count{color:var(--slate);font-size:.95rem}
[data-testid="stHeaderActionElements"],a.anchor,h1 a,h2 a,h3 a,h4 a,h5 a,h6 a{display:none!important}

/* ---------- page header (every inner page) ---------- */
.pm-ph{margin:.2rem 0 1.1rem}
.pm-ph .k{display:inline-flex;align-items:center;gap:.5rem;font:600 .74rem 'IBM Plex Sans',sans-serif;letter-spacing:.09em;text-transform:uppercase;color:var(--accent_d)}
.pm-ph .k i{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 0 var(--ring)}
.pm-ph h1{font-size:clamp(1.7rem,3.2vw,2.35rem);letter-spacing:-.035em;line-height:1.1;margin:.35rem 0 .2rem;padding:0}
.pm-ph .bar{height:3px;width:56px;border-radius:3px;background:linear-gradient(90deg,var(--btn_from),var(--btn_to));margin:.55rem 0 .2rem}
.pm-steps{display:flex;flex-wrap:wrap;gap:.35rem;margin-top:.7rem}
.pm-steps span{display:inline-flex;align-items:center;gap:.4rem;padding:.18rem .7rem;border-radius:999px;font-size:.78rem;color:var(--slate);border:1px solid var(--rule);background:var(--glass)}
.pm-steps span.done{color:var(--ok_fg);background:var(--ok_bg);border-color:transparent}
.pm-steps span.now{color:var(--on_grad);background:linear-gradient(120deg,var(--btn_from),var(--btn_to));border-color:transparent;font-weight:600}

/* ---------- home dashboard ---------- */
.pm-dash{display:flex;align-items:center;justify-content:space-between;gap:1.5rem;flex-wrap:wrap;margin:.2rem 0 1.2rem}
.pm-dash h1{font-size:clamp(1.9rem,3.6vw,2.7rem);letter-spacing:-.04em;line-height:1.05;margin:.3rem 0 .4rem}
.pm-dash p{color:var(--slate);margin:0;max-width:52ch}
.pm-ring{position:relative;width:132px;height:132px;flex:0 0 132px}
.pm-ring svg{width:100%;height:100%;transform:rotate(-90deg)}
.pm-ring circle{fill:none;stroke-width:9;stroke-linecap:round}
.pm-ring .bg{stroke:var(--rule)}
.pm-ring .fg{stroke:url(#pmGrad)}
.pm-ring .v{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.pm-ring .v b{font:700 1.65rem 'Bricolage Grotesque',sans-serif;letter-spacing:-.03em}
.pm-ring .v span{font-size:.72rem;color:var(--slate)}
.pm-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.8rem;margin:0 0 1.2rem}
.pm-tile{background:var(--glass);border:1px solid var(--rule);border-radius:16px;padding:.95rem 1.05rem;box-shadow:var(--shadow)}
.pm-tile .k{font-size:.76rem;letter-spacing:.06em;text-transform:uppercase;color:var(--slate);font-weight:600}
.pm-tile .v{font:700 1.7rem 'Bricolage Grotesque',sans-serif;letter-spacing:-.03em;margin:.15rem 0 0;line-height:1.15}
.pm-tile .s{font-size:.85rem;color:var(--slate)}
.pm-rail{list-style:none;margin:0 0 1.2rem;padding:0;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.8rem;counter-reset:r;position:relative}
.pm-rail li{position:relative;padding:1rem 1rem 1.05rem;background:var(--glass);border:1px solid var(--rule);border-radius:16px;box-shadow:var(--shadow);max-width:none;
}
.pm-rail .n{width:30px;height:30px;border-radius:50%;background:var(--card);border:2px solid var(--rule);font-size:.82rem;font-weight:700;color:var(--slate);
  display:flex;align-items:center;justify-content:center;margin-bottom:.6rem}
.pm-rail .done .n,.pm-rail li.done .n{background:linear-gradient(135deg,var(--btn_from),var(--btn_to));border-color:transparent;color:var(--on_grad)}
.pm-rail li.doing{border-color:var(--accent);box-shadow:0 0 0 4px var(--ring),var(--shadow)}
.pm-rail li.doing .n{border-color:var(--accent);color:var(--accent_d)}
.pm-rail .t{font-weight:600;color:var(--ink);line-height:1.3}
.pm-rail .t .pm-status{display:table;margin-top:.35rem}
.pm-rail .d{color:var(--slate);font-size:.86rem;margin-top:.2rem;line-height:1.4}
@media (max-width:1000px){.pm-rail{grid-template-columns:1fr 1fr}}
@media (max-width:560px){.pm-rail{grid-template-columns:1fr}}
.pm-step{font-size:.85rem;font-weight:600;color:var(--accent_d);margin-bottom:-.3rem}

/* ---------- landing and sign-in ---------- */
.st-key-pm_nav{background:var(--glass);
  border:1px solid var(--rule);border-radius:18px;padding:.5rem 1rem;margin-bottom:.6rem;box-shadow:var(--shadow)}
.pm-nav{display:flex;align-items:center;gap:.6rem;font-family:'Bricolage Grotesque',sans-serif;font-weight:700;font-size:1.35rem;letter-spacing:-.02em}
.pm-nav img{height:34px;width:auto}
.pm-hero{position:relative;text-align:center;padding:5.5rem 0 4.5rem;overflow:hidden;border-radius:20px}
.pm-hero svg{position:absolute;inset:0;width:100%;height:100%;z-index:0;opacity:var(--dot_op);pointer-events:none}
.pm-hero>*:not(svg){position:relative;z-index:1}
.pm-pill{display:inline-block;padding:.28rem .9rem;border:1px solid var(--rule);border-radius:999px;background:var(--card);font-size:.88rem;color:var(--slate)}
.pm-pill b{color:var(--accent_d);font-weight:600}
.pm-hero h1{font-size:clamp(2.5rem,6.2vw,4.9rem);line-height:1.02;letter-spacing:-.045em;font-weight:600;margin:1.4rem auto 1.2rem;max-width:15ch}
.pm-hero p.lead{font-size:1.18rem;color:var(--slate);margin:0 auto;max-width:56ch}
.pm-sec{margin:3.4rem 0 1rem}
.pm-sec .eyebrow{font:600 .74rem 'IBM Plex Sans',sans-serif;letter-spacing:.1em;text-transform:uppercase;color:var(--accent_d);margin-bottom:.4rem}
.pm-sec h2{font-size:clamp(1.7rem,3.4vw,2.4rem);letter-spacing:-.035em;line-height:1.08;margin:0 0 .5rem;max-width:26ch}
.pm-sec p{color:var(--slate);font-size:1.05rem;margin:0}
.pm-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.8rem;margin-top:.4rem}
.pm-stat{text-align:center;padding:1.2rem .6rem;border-radius:18px;background:var(--glass);border:1px solid var(--rule);box-shadow:var(--shadow)}
.pm-stat b{display:block;font:700 clamp(1.9rem,3.6vw,2.7rem) 'Bricolage Grotesque',sans-serif;letter-spacing:-.04em;
  background:linear-gradient(120deg,var(--btn_from),var(--btn_to));-webkit-background-clip:text;background-clip:text;color:transparent}
.pm-stat span{font-size:.9rem;color:var(--slate)}
@media (max-width:760px){.pm-stats{grid-template-columns:1fr 1fr}}
.pm-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:1rem;margin-top:1.4rem}
.pm-cards>.pm-wrap{display:flex}.pm-cards>.pm-wrap>.pm-card{flex:1}
.pm-card{background:var(--glass);border:1px solid var(--rule);border-radius:18px;padding:1.25rem 1.25rem 1.35rem;box-shadow:var(--shadow)}
.pm-card .k{font-family:'Bricolage Grotesque',sans-serif;font-weight:700;font-size:1.15rem;letter-spacing:-.02em;margin:.75rem 0 .3rem}
.pm-card .d{color:var(--slate);font-size:.95rem;line-height:1.5}
.pm-ico{width:42px;height:42px;border-radius:13px;display:flex;align-items:center;justify-content:center;background:var(--accent_soft);transition:background .2s}
.pm-card:hover .pm-ico{background:var(--accent)}
.pm-card:hover .pm-ico svg g{stroke:var(--on_accent)}
.pm-flow{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.8rem;margin-top:1.4rem;position:relative}
.pm-flow::before{content:"";position:absolute;left:8%;right:8%;top:22px;height:2px;background:linear-gradient(90deg,var(--btn_from),var(--btn_to));opacity:.35}
.pm-flow .st{position:relative;text-align:center;padding:0 .3rem}
.pm-flow .n{width:44px;height:44px;border-radius:50%;margin:0 auto .6rem;display:flex;align-items:center;justify-content:center;font:700 1rem 'Bricolage Grotesque',sans-serif;
  color:var(--on_grad);background:linear-gradient(135deg,var(--btn_from),var(--btn_to));box-shadow:0 0 0 6px var(--bg),0 10px 22px -8px var(--ring)}
.pm-flow b{display:block;font-weight:600}.pm-flow span{display:block;color:var(--slate);font-size:.88rem;line-height:1.4;margin-top:.15rem}
@media (max-width:860px){.pm-flow{grid-template-columns:1fr 1fr}.pm-flow::before{display:none}}
.pm-code{background:var(--code_bg);color:var(--code_fg);border-radius:18px;overflow:hidden;box-shadow:var(--shadow);border:1px solid var(--rule)}
.pm-code .bar{display:flex;gap:6px;align-items:center;padding:.65rem .9rem;border-bottom:1px solid rgba(255,255,255,.08);font:500 .8rem 'IBM Plex Mono',monospace;color:#8FA0BC}
.pm-code .bar i{width:10px;height:10px;border-radius:50%;display:inline-block;background:#F0556B}
.pm-code .bar i:nth-child(2){background:#F5A524}.pm-code .bar i:nth-child(3){background:#35C9B0}
.pm-code .bar span{margin-left:.6rem}
.pm-code .body{margin:0;padding:1rem 1.1rem;font:400 .86rem/1.65 'IBM Plex Mono',monospace;color:var(--code_fg);white-space:pre-wrap}
.pm-code .body .ln{display:block;min-height:1.65em}
.pm-code .body .caret{display:inline-block;width:.55em;height:1.05em;background:#35C9B0;vertical-align:text-bottom}
.pm-code .out{border-top:1px solid rgba(255,255,255,.08);padding:.8rem 1.1rem;font:400 .82rem/1.55 'IBM Plex Mono',monospace;color:#7FE3BE}
.pm-code .c{color:#7E8CA8}.pm-code .k{color:#F5A524}.pm-code .s{color:#7FE3BE}
.pm-split{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:2rem;align-items:center;margin-top:1.4rem}
@media (max-width:820px){.pm-split{grid-template-columns:1fr}}
.pm-path{list-style:none;margin:.4rem 0 0;padding:0;counter-reset:s}
.pm-path li{display:flex;gap:.85rem;padding:.7rem 0;border-bottom:1px solid var(--rule);max-width:none}
.pm-path li:last-child{border-bottom:0}
.pm-path .n{flex:0 0 28px;height:28px;border-radius:50%;background:var(--accent_soft);color:var(--accent_d);font-weight:600;font-size:.85rem;display:flex;align-items:center;justify-content:center;transition:background .2s}
.pm-path b{display:block;font-weight:600}
.pm-path span{color:var(--slate);font-size:.93rem}
.pm-auth-title{font-family:'Bricolage Grotesque',sans-serif;font-size:2.1rem;letter-spacing:-.04em;font-weight:600;margin:.2rem 0 .2rem;line-height:1.1}
.st-key-pm_cta{background:linear-gradient(120deg,var(--btn_from),var(--btn_to));border-radius:26px;padding:2.2rem 2rem 1.8rem;margin:3rem 0 1rem;text-align:center;box-shadow:0 24px 60px -24px var(--ring)}
.st-key-pm_cta h2,.st-key-pm_cta p,.st-key-pm_cta [data-testid="stMarkdownContainer"] p{color:var(--on_grad)!important;margin:.2rem auto;text-align:center}
.st-key-pm_cta h2{font-size:clamp(1.6rem,3vw,2.2rem);letter-spacing:-.035em}
.st-key-pm_cta [data-testid="stElementContainer"]:has(button){display:flex;justify-content:center;width:100%;margin-top:.8rem}
.st-key-pm_cta [data-testid="stButton"],.st-key-pm_cta .stButton{width:auto!important;flex:0 0 auto}
.st-key-pm_cta button{background:#FFFFFF!important;color:#06222A!important;border-color:transparent!important;font-weight:600;min-width:12rem}
.st-key-pm_cta button p,.st-key-pm_cta button [data-testid="stMarkdownContainer"] p{color:#06222A!important}
.st-key-pm_cta button:hover{filter:brightness(.96)}
.st-key-top_login button,.st-key-top_start button,.st-key-intro_start button,.st-key-intro_login button,.st-key-auth_back button{min-height:2.9rem}
.st-key-intro_start button,.st-key-intro_login button{min-width:11rem}
.pm-foot{text-align:center;color:var(--slate);font-size:.85rem;margin:1.5rem 0 .5rem}
.pm-logo-d{display:none}
:root[data-pm="dark"] .pm-logo-l{display:none}:root[data-pm="dark"] .pm-logo-d{display:inline}
@media (prefers-color-scheme:dark){:root:not([data-pm]) .pm-logo-l{display:none}:root:not([data-pm]) .pm-logo-d{display:inline}}
@media (max-width:760px){
  .block-container{padding:1rem .8rem 4rem}
  h1{font-size:1.5rem}
  .pm-hero{padding:3rem 0 2.5rem}
  div[data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:.5rem}
  div[data-testid="stHorizontalBlock"]>div{min-width:46%!important;flex:1 1 46%!important}
  .stButton>button,.stDownloadButton>button{min-height:3rem;font-size:1rem}
}
"""


def _vars(name):
    return ";".join(f"--{k}:{v}" for k, v in PALETTES[name].items())


def stylesheet(name=None):
    """Both palettes are in the page. data-pm (set by THEME_JS from the live Streamlit theme) picks one at once, so the
    page changes the moment the student chooses Light or Dark; until then the computer's own setting is used."""
    root = (f":root{{{_vars(name or 'light')}}}" if name else
            f":root{{{_vars('light')}}}@media (prefers-color-scheme:dark){{:root{{{_vars('dark')}}}}}"
            f":root[data-pm=\"light\"]{{{_vars('light')}}}:root[data-pm=\"dark\"]{{{_vars('dark')}}}")
    return "<style>" + root + BASE_CSS + "</style>"


# The only script left: it sets data-pm (light or dark) from the live Streamlit theme so the page changes the moment the
# student picks Light or Dark in the menu. It draws nothing, tracks no cursor and watches no scrolling.
THEME_JS = r"""
(function () {
  var W = window, D = document, root = D.documentElement;
  if (W.__pmLive && W.__pmLive.stop) { try { W.__pmLive.stop(); } catch (e) {} }          // clear the older animated version if a tab still has it
  var old = D.getElementById('pm-bg'); if (old) old.remove();
  function theme() {
    var app = D.querySelector('.stApp'); if (!app) return;
    var c = getComputedStyle(app).backgroundColor.match(/\d+/g); if (!c) return;
    var name = (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) < 128 ? 'dark' : 'light';
    if (root.getAttribute('data-pm') !== name) root.setAttribute('data-pm', name);
  }
  if (W.__pmTheme) W.clearInterval(W.__pmTheme);
  theme(); W.__pmTheme = W.setInterval(theme, 400);
})();
"""

LOADER = """<script>
(function () {
  var P = window.parent.document;
  var old = P.getElementById('pm-theme-js'); if (old) return;
  var s = P.createElement('script'); s.id = 'pm-theme-js'; s.textContent = %s;
  P.head.appendChild(s);
})();
</script>"""


def run_script(doc, height=0):
    """Put a small HTML/JS document on the page. Newer Streamlit asks for st.iframe (components.html is being removed);
    older versions only have components.html, so use whichever exists."""
    if hasattr(st, "iframe"):
        st.iframe(doc, height=max(1, height))      # st.iframe does not accept 0; 1px is invisible
    else:
        import streamlit.components.v1 as components
        components.html(doc, height=height)


def inject_css():
    st.markdown(stylesheet(), unsafe_allow_html=True)
    import json
    run_script(LOADER % json.dumps(THEME_JS))


def dots_svg(count=260, seed=7):
    """A cloud of short dashes thrown outwards from the middle, in the Ideopal colours. Drawn once, behind the headline."""
    rnd = random.Random(seed)
    import math
    colours = ["#F0556B", "#F47B4B", "#F5A524", "#C9B81F", "#35C9B0", "#2B9FD8", "#6B7CFF"]
    w, h, cx, cy = 1200, 620, 600, 300
    out = []
    for _ in range(count):
        ang = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(0.5, 1.0) ** 0.8 * 620
        x, y = cx + math.cos(ang) * r * 1.25, cy + math.sin(ang) * r * 0.62
        if not (4 < x < w - 4 and 4 < y < h - 4):
            continue
        pick = (math.cos(ang - 3.4) + 1) / 2          # colour follows the direction, so it fades round the circle
        colour = colours[min(int(pick * len(colours)), len(colours) - 1)]
        length = rnd.uniform(3, 8) * (0.6 + r / 620)
        dx, dy = math.cos(ang) * length, math.sin(ang) * length
        out.append(f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x + dx:.0f}" y2="{y + dy:.0f}" stroke="{colour}" '
                   f'stroke-width="2.4" stroke-linecap="round" opacity="{rnd.uniform(.35, .95):.2f}"/>')
    return (f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice" aria-hidden="true">' + "".join(out) + "</svg>")


FEATURES = [
    ("#F0556B", "Find your project", "Tell us your branch, domain and budget. Get ideas sized for your level, as a Major project (final year) "
                                  "or a Minor project (2nd or 3rd year), with a PDF for each."),
    ("#2B9FD8", "Learn the basics first", "Short lessons with diagrams, worked examples and videos, then a test. You move on at 50%, so nothing "
                                     "is built on a weak base."),
    ("#F5A524", "Build it section by section", "Every section has complete code files for software projects, or a lab manual for hardware, with "
                                           "how to run it and what you should see."),
    ("#35C9B0", "Buy only what you need", "A parts list priced from real Indian shops, checked against your budget, with links to compare."),
    ("#6B7CFF", "Write it up", "Your IEEE paper and project book or report, drafted from your own build, plus review slides and viva questions."),
    ("#F47B4B", "Work as a team", "Share a team code, see everyone's progress and split the parts cost."),
]

SAMPLE_CODE = ('<span class="c"># Section 3: read the temperature sensor</span>\n'
               '<span class="k">import</span> time\n<span class="k">from</span> machine <span class="k">import</span> ADC, Pin\n&nbsp;\n'
               'sensor = ADC(Pin(<span class="s">34</span>))\n'
               '<span class="k">while</span> True:\n    raw = sensor.read()\n'
               '    celsius = raw * <span class="s">3.3</span> / <span class="s">4095</span> * <span class="s">100</span>\n'
               '    print(<span class="s">"Temp:"</span>, round(celsius, <span class="s">1</span>), <span class="s">"C"</span>)\n    time.sleep(1)')

NAV_STEPS = [
    ("Home", "Your progress at a glance, and one button to carry on where you stopped."),
    ("Project ideas", "Choose Major or Minor, set your budget, and pick the idea you like."),
    ("Foundations", "Lessons, diagrams, videos and a test for each topic. Pass at 50% to unlock the next."),
    ("Plan and build", "Parts list with shop prices, then each section with code or a lab manual."),
    ("Paper and book", "Draft your IEEE paper and project book or report from your own build."),
    ("Reviews and viva", "Review slides and practice questions, with evidence of your progress."),
    ("Team and Privacy", "Join a team, download your data, or delete your account at any time."),
]


def nav_steps_html():
    return '<ol class="pm-path">' + "".join(
        f'<li><div class="n">{i}</div><div><b>{html.escape(t)}</b><span>{html.escape(d)}</span></div></li>'
        for i, (t, d) in enumerate(NAV_STEPS, 1)) + "</ol>"


def _mark(colour):
    """A small mark made of three dashes, like the artwork on the first page."""
    return ('<svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">'
            f'<g stroke="{colour}" stroke-width="3" stroke-linecap="round"><line x1="3" y1="16" x2="9" y2="10"/>'
            '<line x1="9" y1="19" x2="18" y2="10"/><line x1="12" y1="6" x2="17" y2="3"/></g></svg>')


def features_html():
    return '<div class="pm-cards">' + "".join(
        f'<div class="pm-wrap"><div class="pm-card"><div class="pm-ico">{_mark(icon)}</div><div class="k">{html.escape(t)}</div><div class="d">{html.escape(d)}</div></div></div>'
        for i, (icon, t, d) in enumerate(FEATURES)) + "</div>"


def logo_html(width=110):
    """The logo for both themes; CSS shows the one that fits the theme that is on screen."""
    import base64
    from pathlib import Path
    folder = Path(__file__).with_name("assets")
    tags = []
    for cls, name in (("pm-logo-l", "logo.png"), ("pm-logo-d", "logo_light.png")):
        data = base64.b64encode((folder / name).read_bytes()).decode()
        tags.append(f'<img class="{cls}" alt="Ideopal" width="{width}" src="data:image/png;base64,{data}">')
    return "".join(tags)


HERO_DOC = """<!doctype html><html><head><meta charset="utf-8"><style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600&family=IBM+Plex+Sans:wght@400;500&display=swap');
html,body{margin:0;height:100%;background:transparent;overflow:hidden;font-family:'IBM Plex Sans',system-ui,sans-serif}
canvas{position:absolute;inset:0;width:100%;height:100%}
.t{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 1rem 70px;pointer-events:none}
.pill{border:1px solid var(--rule);border-radius:999px;padding:.28rem .9rem;font-size:.88rem;color:var(--slate);background:var(--card)}
.pill b{color:var(--accent);font-weight:600}
h1{font-family:'Bricolage Grotesque','IBM Plex Sans',sans-serif;font-weight:600;font-size:clamp(2.4rem,6.4vw,4.9rem);line-height:1.02;
   letter-spacing:-.045em;margin:1.3rem 0 1.1rem;color:var(--ink);max-width:19ch}
p{font-size:1.15rem;color:var(--slate);margin:0;max-width:56ch;line-height:1.55}
</style></head><body>
<canvas id="c"></canvas>
<div class="t"><span class="pill"><b>Free</b> for B.Tech students: Major and Minor projects</span>
<h1>Build your project. Learn it as you go.</h1>
<p>Ideopal is an AI mentor that takes you from a blank page to a working final-year project: ideas, foundations,
step-by-step code or lab manuals, a parts list with real prices, and your paper and report.</p></div>
<script>
const PAL = {light:{ink:'#0E1726',slate:'#566277',card:'#FFFFFF',rule:'#E2E6EC',accent:'#0B6B70'},
             dark:{ink:'#E8EDF7',slate:'#9BA8BE',card:'#121A2F',rule:'#25304A',accent:'#6FE0D8'}};
function theme(){
  let m = 'light';
  try { m = window.parent.document.documentElement.getAttribute('data-pm') ||
            (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); } catch(e) {}
  const p = PAL[m]; for (const k in p) document.documentElement.style.setProperty('--' + k, p[k]);
}
theme(); setInterval(theme, 300);
const cv = document.getElementById('c'), ctx = cv.getContext('2d');
const COLS = ['#F0556B','#F47B4B','#F5A524','#C9B81F','#35C9B0','#2B9FD8','#6B7CFF'];
let W = 0, H = 0, dots = [], mx = -999, my = -999, rnd = (function(s){return function(){s=(s*16807)%2147483647;return (s-1)/2147483646}})(11);
const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function build(){
  const d = window.devicePixelRatio || 1; W = cv.clientWidth; H = cv.clientHeight;
  cv.width = W * d; cv.height = H * d; ctx.setTransform(d, 0, 0, d, 0, 0); dots = [];
  const n = Math.min(900, Math.floor(W * H / 1500)), cx = W / 2, cy = H / 2 - 20;
  for (let i = 0; i < n; i++) {
    const x = rnd() * W, y = rnd() * H, ex = (x - cx) / (W * 0.30), ey = (y - cy) / (H * 0.30);
    if (ex * ex + ey * ey < 1 && rnd() < 0.9) continue;
    const a = Math.atan2(y - cy, x - cx), pick = (Math.cos(a - 3.4) + 1) / 2;
    dots.push({x, y, a, ox: 0, oy: 0, oa: 0, len: 4 + rnd() * 7, al: 0.35 + rnd() * 0.6, ph: rnd() * 6.28,
               c: COLS[Math.min(Math.floor(pick * COLS.length), COLS.length - 1)]});
  }
}
function frame(t){
  ctx.clearRect(0, 0, W, H); const R = 190;
  for (const p of dots) {
    let tx = 0, ty = 0, ta = p.a, st = 1;
    const dx = p.x - mx, dy = p.y - my, d = Math.hypot(dx, dy);
    if (!calm) { tx = Math.cos(t / 1700 + p.ph) * 1.5; ty = Math.sin(t / 1900 + p.ph) * 1.5; }
    if (d < R) { const f = Math.pow(1 - d / R, 2); tx += dx / (d || 1) * 38 * f; ty += dy / (d || 1) * 38 * f;
                 ta = Math.atan2(my - p.y, mx - p.x); st = 1 + f * 2.4; }
    p.ox += (tx - p.ox) * 0.14; p.oy += (ty - p.oy) * 0.14;
    let da = ta - p.oa; da = Math.atan2(Math.sin(da), Math.cos(da)); p.oa += da * 0.18;
    const x = p.x + p.ox, y = p.y + p.oy, L = p.len * st * 0.5;
    ctx.strokeStyle = p.c; ctx.globalAlpha = Math.min(1, p.al + (st - 1) * 0.25); ctx.lineWidth = 2.4; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(x - Math.cos(p.oa) * L, y - Math.sin(p.oa) * L);
    ctx.lineTo(x + Math.cos(p.oa) * L, y + Math.sin(p.oa) * L); ctx.stroke();
  }
  ctx.globalAlpha = 1; requestAnimationFrame(frame);
}
addEventListener('mousemove', e => { mx = e.clientX; my = e.clientY; });
addEventListener('mouseleave', () => { mx = my = -999; });
addEventListener('touchmove', e => { const t = e.touches[0]; mx = t.clientX; my = t.clientY; }, {passive: true});
addEventListener('resize', build); build(); requestAnimationFrame(frame);
</script></body></html>"""


def hero(height=640):
    """The hero: dashes that turn towards the cursor and lean away from it, with the headline on top."""
    run_script(HERO_DOC, height=height)


def hero_html():
    return ('<div class="pm-hero">'
            '<span class="pm-pill"><b>Free</b> for B.Tech students: Major and Minor projects</span>'
            '<h1>Build your project. Learn it as you go.</h1>'
            '<p class="lead">Ideopal is an AI mentor that takes you from a blank page to a working final-year project: '
            'ideas, foundations, step-by-step code or lab manuals, a parts list with real prices, and your paper and report.</p></div>')


def code_window_html():
    lines = SAMPLE_CODE.split("\n")
    body = "".join(f'<span class="ln">{ln.replace("    ", "&nbsp;&nbsp;&nbsp;&nbsp;") or "&nbsp;"}</span>' for i, ln in enumerate(lines))
    return ('<div class="pm-code"><div class="bar"><i></i><i></i><i></i><span>temperature.py</span></div>'
            f'<div class="body">{body}<span class="caret"></span></div>'
            '<div class="out">Temp: 28.4 C<br>Temp: 28.6 C<br>Expected: a new reading every second.</div></div>')


# ---------------------------------------------------------------------------
# Landing page pieces
# ---------------------------------------------------------------------------
STATS = [("92", 92, "", "domains across every branch"), ("10", 10, "", "branch groups, plus cross-branch ideas"),
         ("50%", 50, "%", "pass mark that unlocks the next step"), ("60", 60, "", "page project book drafted for you")]


def stats_html():
    return '<div class="pm-stats">' + "".join(
        f'<div class="pm-stat"><b>{txt}</b><span>{html.escape(label)}</span></div>'
        for i, (txt, n, suf, label) in enumerate(STATS)) + "</div>"


FLOW = [("Choose", "Pick your branch, domain and budget."), ("Learn", "Short lessons and a test for each topic."),
        ("Plan", "Parts list, diagrams and a build plan."), ("Build", "Code or a lab manual, section by section."),
        ("Publish", "IEEE paper, project book and viva prep.")]


def flow_html():
    return '<div class="pm-flow">' + "".join(
        f'<div class="st"><div class="n">{i}</div><b>{html.escape(t)}</b><span>{html.escape(d)}</span></div>'
        for i, (t, d) in enumerate(FLOW, 1)) + "</div>"


def section_html(eyebrow, title, text=""):
    return (f'<div class="pm-sec"><div class="eyebrow">{html.escape(eyebrow)}</div><h2>{html.escape(title)}</h2>'
            + (f"<p>{html.escape(text)}</p>" if text else "") + "</div>")


# ---------------------------------------------------------------------------
# Inner pages: page header, home dashboard pieces, sidebar profile
# ---------------------------------------------------------------------------
VIEW_STAGE = {"home": ("Overview", None), "ideas": ("Stage 1 / Project idea", 0), "topics": ("Stage 2 / Foundations", 1),
              "lesson": ("Stage 2 / Foundations", 1), "test": ("Stage 2 / Foundations", 1), "result": ("Stage 2 / Foundations", 1),
              "plan": ("Stage 3 / Plan and build", 2), "section": ("Stage 3 / Plan and build", 2),
              "stest": ("Stage 3 / Plan and build", 2), "sresult": ("Stage 3 / Plan and build", 2),
              "final": ("Stage 4 / Paper and book", 3), "prep": ("Reviews and viva", None), "team": ("Team", None),
              "privacy": ("Privacy and data", None), "tools": ("Setup", None), "staff": ("Staff", None)}
STAGE_CHIPS = ["Idea", "Foundations", "Plan and build", "Paper and book"]


def page_header(title, view=None, subtitle=""):
    """The heading of an inner page: a small label, the title, an animated rule and where the student is in the journey."""
    kicker, idx = VIEW_STAGE.get(view, ("Ideopal", None))
    chips = ""
    if idx is not None:
        chips = '<div class="pm-steps">' + "".join(
            f'<span class="{"done" if i < idx else ("now" if i == idx else "")}">{html.escape(c)}</span>' for i, c in enumerate(STAGE_CHIPS)) + "</div>"
    return (f'<div class="pm-ph"><div class="k"><i></i>{html.escape(kicker)}</div><h1>{html.escape(title)}</h1><div class="bar"></div>'
            + (f'<div class="pm-count">{html.escape(subtitle)}</div>' if subtitle else "") + chips + "</div>")


def ring_html(pct, label="complete"):
    import math
    pct = max(0, min(100, int(pct)))
    c = 2 * math.pi * 52
    return ('<div class="pm-ring"><svg viewBox="0 0 120 120"><defs><linearGradient id="pmGrad" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" style="stop-color:var(--btn_from)"/><stop offset="1" style="stop-color:var(--btn_to)"/></linearGradient></defs>'
            '<circle class="bg" cx="60" cy="60" r="52"/>'
            f'<circle class="fg" cx="60" cy="60" r="52" stroke-dasharray="{c:.1f}" stroke-dashoffset="{c * (1 - pct / 100):.1f}" style="--c:{c:.1f}"/></svg>'
            f'<div class="v"><b>{pct}%</b><span>{html.escape(label)}</span></div></div>')


def dash_header(name, pct, text):
    return (f'<div class="pm-dash"><div><div class="pm-ph" style="margin:0"><div class="k"><i></i>Overview</div></div>'
            f'<h1>Welcome, {html.escape(name)}</h1><p>{html.escape(text)}</p></div>{ring_html(pct)}</div>')


def tiles_html(items):
    """items: (label, big value, small text). These are plain tiles with no status chips."""
    return '<div class="pm-tiles">' + "".join(
        f'<div class="pm-tile"><div class="k">{html.escape(k)}</div><div class="v">{html.escape(v)}</div><div class="s">{html.escape(sub)}</div></div>'
        for k, v, sub in items) + "</div>"


def profile_html(name, roll, project_line=""):
    initials = "".join(w[0] for w in name.split()[:2]).upper() or "?"
    return (f'<div class="pm-me"><div class="pm-av">{html.escape(initials)}</div><div class="who"><b>{html.escape(name)}</b>'
            f'<small>{html.escape(roll)}</small>' + (f'<small>{html.escape(project_line)}</small>' if project_line else "") + "</div></div>")
