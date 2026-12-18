#!/usr/bin/env python3
"""Builds a small static site that lists the achievement sets.

Usage: build_site.py OUT_DIR [SET_FILE_OR_DIR ...]   (defaults to sets/)

One page lists the games, one page per game lists its achievements, and the set files are
copied next to them so that they can be downloaded. index.json lists the same sets for the
app (docs/format.md). The site shows what exists; it knows nothing about anybody's progress.
Files that validate.py rejects stop the build.

Standard library only. Every string from a set is escaped before it reaches a page. The
pictures are drawn here as SVG, except the files in site-assets/.
"""

import hashlib
import html
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402

SET_DIR = "/data/peel/achievements/sets"
REPO = "https://github.com/ievy3/Peel-3DS-Achievements"   # the only address outside the site that a page links to
ASSETS = Path(__file__).resolve().parent.parent / "site-assets"  # pictures that are not drawn here

STYLE = """
:root { color-scheme:dark; --bg:#0b0c10; --panel:#14161c; --raise:#1b1e26; --line:#262a34; --ink:#f3f3f5; --dim:#a3a8b4; --accent:#ffa233; --accent2:#ffd08a; --on-accent:#1a1204; --glow:rgba(255,162,51,.14); }
* { box-sizing:border-box; }
html { -webkit-text-size-adjust:100%; scroll-behavior:smooth; }
body { margin:0; min-height:100vh; display:flex; flex-direction:column; background:var(--bg); color:var(--ink);
  font:16px/1.55 "Pretendard Variable", Pretendard, Inter, system-ui, -apple-system, "Segoe UI", "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", sans-serif; }
a { color:inherit; text-decoration:none; }
svg { display:block; }
:focus-visible { outline:2px solid var(--accent); outline-offset:3px; border-radius:6px; }
.sprite { position:absolute; width:0; height:0; overflow:hidden; }
.wrap { width:100%; max-width:1080px; margin:0 auto; padding:0 22px; }
.top { position:sticky; top:0; z-index:5; background:rgba(11,12,16,.78); backdrop-filter:blur(14px); -webkit-backdrop-filter:blur(14px); border-bottom:1px solid rgba(255,255,255,.06); }
.bar { display:flex; align-items:center; gap:14px; height:62px; }
.brand { display:flex; align-items:center; gap:10px; font-weight:750; letter-spacing:-.01em; margin-right:auto; white-space:nowrap; min-width:0; }
.brand svg { flex:none; }
.brand svg { width:30px; height:30px; }
.nav { display:flex; align-items:center; gap:4px; }
.nav a { padding:7px 11px; border-radius:9px; color:var(--dim); font-size:14px; font-weight:600; white-space:nowrap; }
.nav a:hover { color:var(--ink); background:var(--raise); }
.nav svg { width:18px; height:18px; }
.lang { display:flex; flex:none; padding:3px; border-radius:999px; background:var(--panel); border:1px solid var(--line); }
.lang button { border:0; background:none; color:var(--dim); font:inherit; font-size:13px; font-weight:600; padding:4px 11px; border-radius:999px; cursor:pointer; }
.lang button[aria-pressed="true"] { background:var(--raise); color:var(--ink); box-shadow:0 0 0 1px var(--line); }
main { flex:1; width:100%; padding-bottom:90px; }
h1 { margin:0; font-size:clamp(34px, 6.2vw, 58px); line-height:1.06; letter-spacing:-.035em; font-weight:800; overflow-wrap:anywhere; }
h1 em { font-style:normal; background:linear-gradient(100deg, #ffe2b0, var(--accent) 55%, #ff7a2f); -webkit-background-clip:text; background-clip:text; color:transparent; }
h2 { margin:0; font-size:clamp(22px, 3.4vw, 28px); line-height:1.2; letter-spacing:-.02em; font-weight:800; }
.sub { margin:6px 0 0; color:var(--dim); }
.lead { margin:18px 0 0; max-width:500px; color:var(--dim); font-size:18px; }

.hero { position:relative; overflow:hidden; border-bottom:1px solid var(--line);
  background:radial-gradient(620px 380px at 78% 46%, rgba(255,162,51,.17), transparent 70%), radial-gradient(520px 320px at 8% -10%, rgba(90,110,255,.13), transparent 70%); }
.hero::before { content:""; position:absolute; inset:0; pointer-events:none;
  background:linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px) 0 0 / 44px 44px, linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px) 0 0 / 44px 44px;
  -webkit-mask-image:radial-gradient(70% 90% at 70% 40%, #000, transparent 75%); mask-image:radial-gradient(70% 90% at 70% 40%, #000, transparent 75%); }
.hero .wrap { position:relative; display:grid; grid-template-columns:minmax(0, 1.05fr) minmax(0, .95fr); gap:24px; align-items:center; padding-top:clamp(36px, 7vw, 76px); padding-bottom:clamp(36px, 7vw, 76px); }
.badge { display:inline-flex; align-items:center; gap:8px; margin-bottom:18px; padding:5px 12px 5px 10px; border-radius:999px; border:1px solid rgba(255,162,51,.35); background:var(--glow); color:var(--accent2); font-size:13px; font-weight:650; }
.badge i { width:7px; height:7px; border-radius:50%; background:var(--accent); box-shadow:0 0 0 4px rgba(255,162,51,.2); }
.cta { display:flex; flex-wrap:wrap; gap:10px; margin-top:28px; }
.button { display:inline-flex; align-items:center; gap:8px; height:46px; padding:0 20px; border-radius:13px; font-weight:700; white-space:nowrap; border:1px solid transparent; transition:transform .15s, filter .15s, background .15s, border-color .15s; }
.button svg { width:17px; height:17px; }
.button.main { background:linear-gradient(180deg, #ffb655, var(--accent)); color:var(--on-accent); box-shadow:0 10px 28px -12px rgba(255,162,51,.75), inset 0 1px 0 rgba(255,255,255,.4); }
.button.main:hover { filter:brightness(1.07); transform:translateY(-1px); }
.button.ghost { background:rgba(255,255,255,.05); border-color:var(--line); }
.button.ghost:hover { background:var(--raise); border-color:#3a4050; }
.stats { display:flex; flex-wrap:wrap; gap:8px 30px; margin:34px 0 0; padding:0; list-style:none; }
.stats b { display:block; font-size:26px; line-height:1.15; letter-spacing:-.02em; font-variant-numeric:tabular-nums; }
.stats span { color:var(--dim); font-size:13px; }

.art { position:relative; width:100%; max-width:460px; aspect-ratio:960/894; margin:0 auto; }
.art .device { position:absolute; inset:0; width:100%; height:100%; animation:float 7s ease-in-out infinite; }
.art img.device { object-fit:contain; filter:drop-shadow(0 30px 40px rgba(0,0,0,.6)) drop-shadow(0 0 34px rgba(255,162,51,.16)); }
.art .m { position:absolute; filter:drop-shadow(0 10px 14px rgba(0,0,0,.5)); animation:float 6s ease-in-out infinite; }
.art .m1 { width:16%; left:-9%; top:44%; rotate:-14deg; animation-delay:-2s; }
.art .m2 { width:13%; right:-7%; top:6%; rotate:12deg; animation-delay:-4s; }
.art .m3 { width:10%; right:-4%; bottom:4%; rotate:-8deg; animation-delay:-1s; }
.art .spark { position:absolute; color:var(--accent2); animation:twinkle 3.2s ease-in-out infinite; }
.art .s1 { width:5%; left:16%; top:12%; } .art .s2 { width:3.4%; right:22%; top:30%; animation-delay:-1.1s; } .art .s3 { width:4%; left:30%; bottom:6%; animation-delay:-2.2s; }
.toast { position:absolute; left:-9%; top:-6%; display:flex; align-items:center; gap:11px; max-width:78%; padding:10px 16px 10px 10px; border-radius:16px;
  background:rgba(27,30,38,.86); border:1px solid rgba(255,255,255,.12); backdrop-filter:blur(10px); -webkit-backdrop-filter:blur(10px);
  box-shadow:0 18px 40px -16px rgba(0,0,0,.8), 0 0 0 1px rgba(255,162,51,.12); animation:float 6.5s ease-in-out infinite; animation-delay:-3s; }
.toast svg { flex:none; width:38px; height:38px; }
.toast small { display:block; color:var(--accent2); font-size:11.5px; font-weight:700; letter-spacing:.04em; text-transform:uppercase; }
.toast b { display:block; font-size:14.5px; line-height:1.3; }
@keyframes float { 0%, 100% { translate:0 0; } 50% { translate:0 -9px; } }
@keyframes twinkle { 0%, 100% { opacity:.25; scale:.8; } 50% { opacity:1; scale:1.1; } }

section.block { padding-top:clamp(44px, 7vw, 72px); scroll-margin-top:62px; }
.steps { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:14px; margin:22px 0 0; padding:0; list-style:none; counter-reset:step; }
.steps li { position:relative; padding:22px 20px 20px; border-radius:20px; background:linear-gradient(180deg, var(--panel), rgba(20,22,28,.5)); border:1px solid var(--line); counter-increment:step; }
.steps li::after { content:counter(step); position:absolute; right:18px; top:12px; font-size:44px; font-weight:800; line-height:1; color:rgba(255,255,255,.06); }
.steps .ico { display:grid; place-items:center; width:44px; height:44px; border-radius:13px; background:var(--glow); color:var(--accent); border:1px solid rgba(255,162,51,.25); }
.steps .ico svg { width:22px; height:22px; }
.steps b { display:block; margin-top:14px; font-size:17px; letter-spacing:-.01em; }
.steps p { margin:5px 0 0; color:var(--dim); font-size:14.5px; }
code { font-family:ui-monospace, "SF Mono", Consolas, monospace; font-size:.9em; color:var(--ink); overflow-wrap:anywhere; }

.sethead { display:flex; flex-wrap:wrap; align-items:flex-end; justify-content:space-between; gap:14px 20px; }
.find { position:relative; flex:1; min-width:240px; max-width:380px; }
.find svg { position:absolute; left:15px; top:50%; width:17px; height:17px; margin-top:-8.5px; color:var(--dim); pointer-events:none; }
.find input { width:100%; height:46px; padding:0 14px 0 43px; border-radius:13px; border:1px solid var(--line); background:var(--panel); color:var(--ink); font:inherit; font-size:15px; }
.find input::placeholder { color:var(--dim); }
.find input:focus { outline:none; border-color:var(--accent); box-shadow:0 0 0 3px var(--glow); }
.grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(290px, 100%), 1fr)); gap:14px; margin:22px 0 0; padding:0; list-style:none; }
.card { position:relative; display:flex; gap:15px; align-items:center; height:100%; padding:15px; border-radius:20px; background:var(--panel); border:1px solid var(--line); transition:transform .15s, border-color .15s, background .15s, box-shadow .15s; }
.card:hover { transform:translateY(-3px); border-color:rgba(255,162,51,.6); background:var(--raise); box-shadow:0 18px 34px -22px rgba(255,162,51,.55); }
.tile { flex:none; width:68px; height:68px; border-radius:18px; box-shadow:inset 0 0 0 1px rgba(255,255,255,.14), 0 8px 18px -10px rgba(0,0,0,.9); }
.tile.big { width:104px; height:104px; border-radius:27px; }
.tile text { font:800 27px/1 system-ui, -apple-system, "Segoe UI", "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", sans-serif; fill:#fff; }
.grow { min-width:0; flex:1; }
.name { display:block; font-weight:700; font-size:17px; line-height:1.3; letter-spacing:-.01em; overflow-wrap:anywhere; }
.id { font-family:ui-monospace, "SF Mono", Consolas, monospace; font-size:12.5px; color:var(--dim); overflow-wrap:anywhere; }
.meta { display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px; margin-top:8px; color:var(--dim); font-size:13.5px; }
.pill { display:inline-flex; align-items:center; gap:5px; padding:2px 9px 2px 7px; border-radius:999px; background:var(--glow); color:var(--accent); font-weight:700; font-size:13px; white-space:nowrap; font-variant-numeric:tabular-nums; }
.pill svg { width:13px; height:13px; }
.chip { padding:2px 10px; border-radius:12px; border:1px solid var(--line); background:var(--panel); color:var(--dim); font-size:13px; overflow-wrap:anywhere; }
.empty { margin:22px 0 0; padding:40px 22px; border-radius:22px; border:1px dashed #343946; color:var(--dim); text-align:center; }
.empty > svg { width:150px; height:auto; margin:0 auto 16px; }
.empty b { display:block; color:var(--ink); font-size:18px; }
.empty p { max-width:440px; margin:6px auto 0; }
.empty .button { margin-top:18px; }

.make { display:flex; flex-wrap:wrap; align-items:center; gap:18px 26px; padding:clamp(22px, 4vw, 34px); border-radius:24px; border:1px solid rgba(255,162,51,.28);
  background:radial-gradient(420px 220px at 100% 0%, rgba(255,162,51,.2), transparent 70%), var(--panel); }
.make > div:first-child { flex:1; min-width:min(250px, 100%); }
.make .cta { margin:0; }

.back { display:inline-flex; align-items:center; gap:6px; margin:26px 0 20px; color:var(--dim); font-size:14px; font-weight:600; }
.back:hover { color:var(--ink); }
.back svg { width:15px; height:15px; }
.game { position:relative; overflow:hidden; display:flex; gap:22px; align-items:center; padding:clamp(20px, 4vw, 30px); border-radius:24px; border:1px solid var(--line);
  background:radial-gradient(460px 240px at 0% 0%, hsla(var(--h), 75%, 55%, .22), transparent 70%), var(--panel); }
.game h1 { font-size:clamp(26px, 5vw, 40px); letter-spacing:-.03em; }
.get { display:flex; flex-wrap:wrap; align-items:center; gap:14px 18px; margin:14px 0 0; padding:16px 18px; border-radius:20px; background:var(--panel); border:1px solid var(--line); }
.get p { flex:1; min-width:220px; margin:0; color:var(--dim); font-size:14px; }
.listhead { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:8px 16px; margin:38px 0 14px; }
.tiers { display:flex; flex-wrap:wrap; gap:6px 16px; margin:0; padding:0; list-style:none; color:var(--dim); font-size:13px; }
.tiers li { display:flex; align-items:center; gap:5px; } .tiers svg { width:22px; height:22px; }
.items { margin:0; padding:0; list-style:none; border-radius:22px; background:var(--panel); border:1px solid var(--line); overflow:hidden; }
.items > li { display:flex; gap:15px; padding:17px 19px; border-top:1px solid var(--line); transition:background .15s; }
.items > li:first-child { border-top:0; }
.items > li:hover { background:var(--raise); }
.medal { flex:none; width:46px; height:46px; filter:drop-shadow(0 5px 7px rgba(0,0,0,.45)); }
.head { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; }
.desc { margin:3px 0 0; color:var(--dim); overflow-wrap:anywhere; }
details { margin-top:8px; }
summary { display:inline-block; cursor:pointer; color:var(--dim); font-size:13px; font-weight:600; list-style:none; }
summary::-webkit-details-marker { display:none; }
summary::before { content:"+ "; } details[open] summary::before { content:"\\2212  "; }
summary:hover { color:var(--ink); }
details code { display:block; margin-top:8px; padding:10px 12px; border-radius:10px; background:var(--bg); border:1px solid var(--line); font-size:12.5px; line-height:1.5; }
footer { border-top:1px solid var(--line); color:var(--dim); font-size:13px; }
footer .wrap { display:flex; flex-wrap:wrap; justify-content:space-between; gap:8px 24px; padding-top:22px; padding-bottom:36px; }
footer a { color:var(--ink); font-weight:600; } footer a:hover { color:var(--accent); }
[hidden] { display:none !important; }
html:not(.js) .lang, html:not(.js) .find { display:none; }
html[data-lang="ko"] .en, html[data-lang="en"] .ko { display:none; }
@media (max-width:860px) { .hero .wrap { grid-template-columns:1fr; } .art { max-width:400px; margin-top:8px; } .steps { grid-template-columns:1fr; } }
@media (max-width:680px) { .brand .more { display:none; } }
@media (max-width:560px) { .nav a.txt { display:none; } .bar { gap:8px; } .wrap { padding:0 16px; } .lang button { padding:4px 9px; } .game { align-items:flex-start; gap:15px; } .tile.big { width:72px; height:72px; border-radius:19px; } .find { max-width:none; } }
@media (prefers-reduced-motion: reduce) { html { scroll-behavior:auto; } .art *, .card, .button { animation:none !important; transition:none; } .card:hover, .button.main:hover { transform:none; } }
"""


def icon(path, width="2.2"):
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>')


ICON = {
    "trophy": icon('<path d="M8 4h8v6a4 4 0 0 1-8 0z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 14v4M8.5 20h7"/>'),
    "search": icon('<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>'),
    "down": icon('<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>', "2.4"),
    "left": icon('<path d="M14 6l-6 6 6 6"/>', "2.4"),
    "right": icon('<path d="M5 12h14M13 6l6 6-6 6"/>', "2.4"),
    "card": icon('<path d="M7 3h8l4 4v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M10 3v4M13 3v4M9.5 13h5M9.5 17h5"/>', "2"),
    "pen": icon('<path d="M4 20l1-4L16 5l3 3L8 19z"/><path d="M14 7l3 3"/>'),
    "play": icon('<rect x="3" y="7" width="18" height="11" rx="3.5"/><path d="M8 10.5v4M6 12.5h4"/><circle cx="16" cy="12.5" r="1.2"/>', "2"),
    "spark": '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 0c.9 6.6 5.4 11.1 12 12-6.6.9-11.1 5.400-12 12-.9-6.600-5.400-11.100-12-12 6.600-.9 11.100-5.400 12-12z"/></svg>',
    "github": '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 1.5a10.5 10.5 0 0 0-3.320 20.460c.52.100.71-.23.71-.5v-1.960c-2.920.640-3.540-1.240-3.540-1.240-.48-1.210-1.170-1.540-1.170-1.540-.950-.650.070-.640.070-.640 1.060.070 1.610 1.080 1.610 1.080.940 1.600 2.460 1.140 3.060.870.090-.680.370-1.140.670-1.400-2.330-.270-4.780-1.170-4.780-5.190 0-1.150.410-2.080 1.080-2.820-.110-.270-.470-1.340.100-2.780 0 0 .880-.280 2.890 1.080a10 10 0 0 1 5.260 0c2-1.360 2.880-1.080 2.880-1.080.570 1.440.210 2.510.100 2.780.670.740 1.080 1.670 1.080 2.820 0 4.030-2.460 4.920-4.800 5.180.380.330.710.970.710 1.950v2.890c0 .280.190.610.720.500A10.500 10.500 0 0 0 12 1.500z"/></svg>',
}

LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#ffc56e"/><stop offset="1" stop-color="#ff8a1f"/></linearGradient></defs>'
        '<rect width="64" height="64" rx="17" fill="url(#lg)"/>'
        '<path d="M22 15h20v12a10 10 0 0 1-20 0z" fill="#1a1204"/>'
        '<path d="M22 19h-6a7 7 0 0 0 7 9M42 19h6a7 7 0 0 1-7 9" fill="none" stroke="#1a1204" stroke-width="4" stroke-linecap="round"/>'
        '<path d="M32 36v8M24 48h16" fill="none" stroke="#1a1204" stroke-width="5" stroke-linecap="round"/></svg>')

# name, most points, Korean, English, light, mid, dark
TIERS = (("bronze", 5, "동", "Bronze", "#f6c19a", "#c9763c", "#7a3f18"),
         ("silver", 25, "은", "Silver", "#f4f6fa", "#aab3c2", "#5c6676"),
         ("gold", None, "금", "Gold", "#fff0b8", "#ffb52e", "#a35a00"))
STAR = "M24 13.200l2.650 5.380 5.930.860-4.290 4.180 1.010 5.910L24 26.740l-5.300 2.790 1.010-5.910-4.290-4.180 5.930-.860z"


def sprite():
    """The medals, drawn once and used wherever a page needs one."""
    parts = []
    for name, _, _, _, light, mid, dark in TIERS:
        parts.append(
            f'<linearGradient id="g-{name}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{light}"/>'
            f'<stop offset=".5" stop-color="{mid}"/><stop offset="1" stop-color="{dark}"/></linearGradient>'
            f'<symbol id="medal-{name}" viewBox="0 0 48 48">'
            '<path d="M14 2h8l4 13h-8z" fill="#5b7cff"/><path d="M34 2h-8l-4 13h8z" fill="#3f59c9"/>'
            f'<circle cx="24" cy="29" r="16.500" fill="url(#g-{name})"/>'
            f'<circle cx="24" cy="29" r="12.500" fill="none" stroke="{dark}" stroke-opacity=".55" stroke-width="1.500"/>'
            f'<path d="{STAR}" transform="translate(0 7.500)" fill="{dark}" fill-opacity=".8"/>'
            '<path d="M12 21a14 14 0 0 1 9-7" fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="2" stroke-linecap="round"/>'
            '</symbol>')
    return f'<svg class="sprite" aria-hidden="true"><defs>{"".join(parts)}</defs></svg>'


def tier_of(points):
    return next(tier[0] for tier in TIERS if tier[1] is None or points <= tier[1])


def use(name, cls="medal"):
    return f'<svg class="{cls}" viewBox="0 0 48 48" aria-hidden="true"><use href="#medal-{name}"/></svg>'


SCRIPT = """
(function () {
  var root = document.documentElement, key = "peel-ach-lang";
  root.classList.add("js");
  function set(lang) {
    root.dataset.lang = lang;
    root.lang = lang;
    var buttons = document.querySelectorAll(".lang button");
    for (var i = 0; i < buttons.length; i++) buttons[i].setAttribute("aria-pressed", String(buttons[i].value === lang));
    var search = document.getElementById("q");
    if (search) { search.placeholder = search.dataset[lang]; search.setAttribute("aria-label", search.dataset[lang]); }
  }
  var saved = null;
  try { saved = localStorage.getItem(key); } catch (e) {}
  set(saved === "ko" ? "ko" : "en");
  document.addEventListener("click", function (event) {
    var button = event.target.closest ? event.target.closest(".lang button") : null;
    if (!button) return;
    set(button.value);
    try { localStorage.setItem(key, button.value); } catch (e) {}
  });
  var search = document.getElementById("q");
  function filter() {
    var words = search.value.normalize("NFKC").toLowerCase().split(/\\s+/).filter(Boolean), shown = 0;
    var items = document.querySelectorAll("#games > li");
    for (var i = 0; i < items.length; i++) {
      var text = items[i].dataset.find, hit = true;
      for (var j = 0; j < words.length; j++) if (text.indexOf(words[j]) < 0) hit = false;
      items[i].hidden = !hit;
      if (hit) shown++;
    }
    document.getElementById("none").hidden = shown > 0;
  }
  if (search) {
    search.addEventListener("input", filter);
    // The browser may bring back what was typed when the page is shown again.
    window.addEventListener("pageshow", filter);
    filter();
  }
})();
"""


def esc(value):
    return html.escape(str(value), quote=True)


def both(ko, en):
    """The same phrase in the two languages of the site; one of them is hidden by CSS."""
    return f'<span class="ko" lang="ko">{ko}</span><span class="en" lang="en">{en}</span>'


def plural(count, word):
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def hue(data):
    return hashlib.sha256(data["title_id"].encode("ascii")).digest()[0] * 360 // 256


def tile(data, big=False):
    """A cover drawn from the title ID, with the first character of the title: there is no box art to show."""
    seed = hashlib.sha256(data["title_id"].encode("ascii")).digest()
    h, kind, key = hue(data), seed[1] % 4, esc(data["title_id"])
    x, y = 8 + seed[2] % 44, 8 + seed[3] % 44
    if kind == 0:
        shapes = "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for r in (10, 22, 34, 46))
    elif kind == 1:
        shapes = "".join(f'<path d="M{o} 64 {o + 64} 0"/>' for o in range(-56, 60, 14))
    elif kind == 2:
        shapes = "".join(f'<circle cx="{6 + 12 * i}" cy="{6 + 12 * j}" r="1.600" fill="#fff" stroke="none"/>'
                         for i in range(5) for j in range(5))
    else:
        shapes = (f'<path d="M{x - 9} {y}h18M{x} {y - 9}v18" stroke-width="6"/>'
                  f'<circle cx="{60 - x}" cy="{60 - y}" r="9"/><circle cx="{60 - x}" cy="{y}" r="3.500"/>')
    letter = next((c for c in data["title"] if c.isalnum()), "?").upper()
    return (f'<svg class="tile{" big" if big else ""}" viewBox="0 0 60 60" aria-hidden="true">'
            f'<defs><linearGradient id="t{key}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="hsl({h},78%,58%)"/><stop offset="1" stop-color="hsl({(h + 48) % 360},72%,30%)"/>'
            f'</linearGradient></defs><rect width="60" height="60" fill="url(#t{key})"/>'
            f'<g fill="none" stroke="#fff" stroke-width="2" stroke-opacity=".2" fill-opacity=".2">{shapes}</g>'
            f'<text x="30" y="31" text-anchor="middle" dominant-baseline="central">{esc(letter)}</text></svg>')


def tiers():
    parts, low = [], 0
    for name, limit, ko, en, *_ in TIERS:
        span = f"{low}–{limit}" if limit is not None else f"{low}+"
        parts.append(f'<li>{use(name, "")}{both(f"{ko} {span}점", f"{en} {span} pts")}</li>')
        low = (limit or 0) + 1
    return f'<ul class="tiers">{"".join(parts)}</ul>'


def pill(points):
    return (f'<span class="pill">{ICON["trophy"]}{points:,}'
            f'<span class="ko" lang="ko">점</span><span class="en" lang="en">&nbsp;pts</span></span>')


def out_link(path, cls, inner):
    return f'<a class="{cls}" href="{REPO}{path}" rel="noopener">{inner}</a>'


def page(title, body, home="index.html"):
    # data-lang="en" is what shows without JavaScript.
    return f"""<!DOCTYPE html>
<html lang="en" data-lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#0b0c10">
<meta name="description" content="Achievement sets for 3DS games on Peel 3DS.">
<title>{esc(title)}</title>
<link rel="icon" type="image/svg+xml" href="assets/favicon.svg">
<style>{STYLE}</style>
</head>
<body>
{sprite()}
<header class="top"><div class="wrap bar">
<a class="brand" href="index.html">{LOGO.replace("<svg ", '<svg aria-hidden="true" ', 1)}<span>Peel 3DS <span class="more">{both("업적", "Achievements")}</span></span></a>
<nav class="nav"><a class="txt" href="{home}#sets">{both("세트", "Sets")}</a><a class="txt" href="{home}#how">{both("사용법", "How it works")}</a>{out_link("", "", ICON["github"] + '<span class="sprite">GitHub</span>')}</nav>
<div class="lang" role="group" aria-label="Language"><button type="button" value="en" aria-pressed="true">English</button><button type="button" value="ko" aria-pressed="false">한국어</button></div>
</div></header>
<main>
{body}
</main>
<footer><div class="wrap"><span>{both("진행 상황은 기기에만 저장되며 이곳에는 없습니다.", "Progress stays on the device and is not shown here.")}</span>
<span>{out_link("", "", "GitHub")} · {out_link("/blob/main/LICENSE", "", "MIT")}</span></div></footer>
<script>{SCRIPT}</script>
</body>
</html>
"""


def hero(sets):
    total = sum(len(data["achievements"]) for data in sets)
    points = sum(item["points"] for data in sets for item in data["achievements"])
    return (
        '<section class="hero"><div class="wrap"><div>'
        f'<span class="badge"><i></i>{both("개발 중인 기능", "In development")}</span>'
        f'<h1>{both("3DS 게임에 <em>업적</em>을", "<em>Achievements</em> for your 3DS games")}</h1>\n'
        f'<p class="lead">{both("Peel 3DS에서 쓰는 게임별 업적 세트입니다. 세트를 받아 기기에 넣고 플레이하면 업적이 열립니다. 모든 기록은 기기에만 남습니다.", "Achievement sets for Peel 3DS. Download a set, copy it to your device and unlock as you play. Everything stays on your device.")}</p>\n'
        f'<div class="cta"><a class="button main" href="#sets">{both("세트 둘러보기", "Browse sets")}{ICON["right"]}</a>'
        f'{out_link("/blob/main/docs/authoring.md", "button ghost", ICON["pen"] + both("세트 만들기", "Make a set"))}</div>\n'
        f'<ul class="stats"><li><b>{len(sets):,}</b>{both("게임", "Games")}</li>'
        f'<li><b>{total:,}</b>{both("업적", "Achievements")}</li>'
        f'<li><b>{points:,}</b>{both("점수", "Points")}</li></ul></div>\n'
        '<div class="art" aria-hidden="true">'
        '<img class="device" src="assets/device.webp" width="960" height="894" alt="">'
        f'{use("gold", "m m1")}{use("silver", "m m2")}{use("bronze", "m m3")}'
        + "".join(ICON["spark"].replace("<svg ", f'<svg class="spark s{n}" ', 1) for n in (1, 2, 3)) +
        f'<div class="toast">{use("gold", "")}<div><small>{both("업적 달성", "Achievement unlocked")}</small>'
        f'<b>{both("첫 클리어 · 50점", "First clear · 50 pts")}</b></div></div>'
        '</div></div></section>\n'
    )


def how(sets):
    first = (both("아래 목록에서 게임을 찾아 세트 파일을 받습니다.", "Find your game in the list below and download its set file.") if sets else
             both("세트가 올라오면 아래 목록에서 게임을 찾아 받을 수 있습니다.", "When sets are published, you will find your game in the list below."))
    steps = (
        ("down", both("세트 받기", "Download a set"), first),
        ("card", both("기기에 넣기", "Copy it to the device"),
         both(f"파일을 기기의 <code>{SET_DIR}</code> 폴더에 넣습니다. 폴더가 없으면 만듭니다. 개발 빌드에서는 게임 목록의 관리 → 업적 세트에서 세트를 바로 받을 수도 있습니다.", f"Put the file in <code>{SET_DIR}</code> on the device. Make the folder if it is missing. The development build can also fetch a set itself, from a game's tools in the library.")),
        ("play", both("플레이하기", "Play"),
         both("조건을 채우면 알림이 뜨고, 일시정지 메뉴의 업적 탭에서 목록을 볼 수 있습니다.", "A notice appears when you unlock one, and the Achievements tab of the pause menu shows the list.")),
    )
    rows = "".join(f'<li><span class="ico">{ICON[name]}</span><b>{title}</b><p>{text}</p></li>' for name, title, text in steps)
    return (f'<section class="block wrap" id="how"><h2>{both("사용법", "How it works")}</h2>'
            f'<p class="sub">{both("계정도, 로그인도 필요 없고, 플레이할 때는 온라인 연결도 필요 없습니다. 아직 Peel 3DS 정식 릴리스에는 들어 있지 않은 기능입니다.", "No account, no sign-in, and nothing online while you play. Not in a released Peel 3DS yet.")}</p>'
            f'<ol class="steps">{rows}</ol></section>\n')


EMPTY = ('<svg viewBox="0 0 150 96" fill="none" aria-hidden="true">'
         '<rect x="8" y="22" width="40" height="52" rx="10" stroke="#343946" stroke-width="2" stroke-dasharray="5 5"/>'
         '<rect x="102" y="22" width="40" height="52" rx="10" stroke="#343946" stroke-width="2" stroke-dasharray="5 5"/>'
         '<rect x="51" y="10" width="48" height="76" rx="12" fill="#1b1e26" stroke="#ffa233" stroke-opacity=".7" stroke-width="2"/>'
         '<path d="M75 36v24M63 48h24" stroke="#ffa233" stroke-width="4" stroke-linecap="round"/></svg>')


def index_page(sets):
    cards = []
    for data in sets:
        items = data["achievements"]
        find = unicodedata.normalize("NFKC", f'{data["title"]} {data["title_id"]}').lower()
        cards.append(
            f'<li data-find="{esc(find)}"><a class="card" href="{esc(data["title_id"])}.html">{tile(data)}'
            f'<span class="grow"><span class="name">{esc(data["title"])}</span>'
            f'<span class="id">{esc(data["title_id"])}</span>'
            f'<span class="meta">{both(f"업적 {len(items):,}개", plural(len(items), "achievement"))}'
            f'{pill(sum(item["points"] for item in items))}</span></span></a></li>'
        )
    if sets:
        find = (f'<div class="find">{ICON["search"]}<input id="q" type="search" autocomplete="off" '
                'data-ko="게임 이름이나 타이틀 ID로 찾기" data-en="Find by game name or title ID" '
                'placeholder="Find by game name or title ID" aria-label="Find by game name or title ID"></div>')
        listing = (f'<ul class="grid" id="games">\n{chr(10).join(cards)}\n</ul>\n'
                   f'<div role="status"><p id="none" class="empty" hidden>{both("찾는 게임이 없습니다.", "No game matches.")}</p></div>')
    else:
        find = ""
        listing = (f'<div class="empty">{EMPTY}<b>{both("아직 올라온 세트가 없습니다.", "There are no sets yet.")}</b>'
                   f'<p>{both("좋아하는 게임의 첫 세트를 만들어 보세요.", "Be the first to make one for a game you like.")}</p>'
                   f'{out_link("/blob/main/docs/authoring.md", "button ghost", ICON["pen"] + both("만드는 방법", "How to make a set"))}</div>')
    body = (
        hero(sets) + how(sets) +
        f'<section class="block wrap" id="sets"><div class="sethead"><div><h2>{both("업적 세트", "Achievement sets")}</h2>'
        f'<p class="sub">{both("게임을 골라 어떤 업적이 있는지 확인하세요.", "Pick a game to see what there is to unlock.")}</p></div>{find}</div>\n'
        f'{listing}</section>\n'
        f'<section class="block wrap"><div class="make"><div><h2>{both("세트를 직접 만들어 보세요", "Make a set for your favourite game")}</h2>'
        f'<p class="sub">{both("세트는 JSON 파일 하나입니다. 조건식 문법과 검사 도구가 저장소에 있습니다.", "A set is one JSON file. The trigger syntax and the checking tools are in the repository.")}</p></div>'
        f'<div class="cta">{out_link("/blob/main/docs/authoring.md", "button main", both("작성 안내", "Authoring guide") + ICON["right"])}'
        f'{out_link("/blob/main/docs/format.md", "button ghost", both("파일 형식", "File format"))}</div></div></section>'
    )
    return page("Peel 3DS achievement sets", body, home="")


def set_page(data):
    items = data["achievements"]
    title_id = esc(data["title_id"])
    chips = [f'<span class="chip">{both(f"업적 {len(items):,}개", plural(len(items), "achievement"))}</span>',
             pill(sum(item["points"] for item in items))]
    if "revision" in data:
        chips.append(f'<span class="chip">{both(f"{esc(data["revision"])}판", f"Revision {esc(data["revision"])}")}</span>')
    if data.get("authors"):
        names = esc(", ".join(data["authors"]))
        chips.append(f'<span class="chip">{both(f"제작 {names}", f"By {names}")}</span>')
    rows = []
    for item in items:
        rows.append(
            f'<li>{use(tier_of(item["points"]))}<div class="grow">'
            f'<div class="head"><span class="name">{esc(item["title"])}</span>{pill(item["points"])}</div>'
            f'<p class="desc">{esc(item["description"])}</p>'
            f'<details><summary>{both("조건식 보기", "Show trigger")}</summary><code>{esc(item["trigger"])}</code></details>'
            f'</div></li>'
        )
    body = (
        '<div class="wrap">'
        f'<a class="back" href="index.html#sets">{ICON["left"]}{both("모든 게임", "All games")}</a>\n'
        f'<div class="game" style="--h:{hue(data)}">{tile(data, big=True)}<div class="grow"><h1>{esc(data["title"])}</h1>'
        f'<div class="id">{title_id}</div><div class="meta">{"".join(chips)}</div></div></div>\n'
        f'<div class="get"><a class="button main" href="sets/{title_id}.json" download>{ICON["down"]}{both("세트 받기", "Download set")}</a>'
        f'<p>{both(f"받은 파일을 기기의 <code>{SET_DIR}</code> 폴더에 넣으세요. 게임을 시작할 때 읽습니다. 개발 빌드에서는 게임 목록의 관리 → 업적 세트에서 바로 받을 수도 있습니다. 아직 Peel 3DS 정식 릴리스에는 들어 있지 않은 기능입니다.", f"Put the file in <code>{SET_DIR}</code> on the device. It is read when the game starts. The development build can also fetch it from the game's tools in the library. Not in a released Peel 3DS yet.")}</p></div>\n'
        f'<div class="listhead"><h2>{both("업적", "Achievements")}</h2>{tiers()}</div>\n'
        f'<ul class="items">\n{chr(10).join(rows)}\n</ul></div>'
    )
    return page(f'{data["title"]} · Peel 3DS achievements', body)


def index_json(sets):
    """The list the app reads to find the set of a game. Takes (set, bytes of its file as served) pairs."""
    entries = []
    for data, content in sets:
        items = data["achievements"]
        entries.append({"title_id": data["title_id"], "title": data["title"], "revision": data.get("revision", 1),
                        "achievements": len(items), "points": sum(item["points"] for item in items),
                        "file": f'sets/{data["title_id"]}.json', "size": len(content),
                        "sha256": hashlib.sha256(content).hexdigest()})
    entries.sort(key=lambda entry: entry["title_id"])
    return json.dumps({"format": 1, "sets": entries}, ensure_ascii=False, separators=(",", ":")) + "\n"


def collect(paths):
    """Returns (path, set) pairs, or exits when a file is not a valid set."""
    files = []
    for path in paths:
        if path.is_dir():
            files.extend(sorted(path.glob("*.json")))
        elif path.exists():
            files.append(path)
        else:
            sys.exit(f"{path}: no such file or directory")
    sets, seen, failed, done = [], {}, False, set()
    for path in files:
        if path.resolve() in done:  # named twice
            continue
        done.add(path.resolve())
        problems = validate.check_set(path)
        if not problems:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["title_id"] in seen:
                problems = [f'same title as {seen[data["title_id"]]}']
            else:
                seen[data["title_id"]] = path
                sets.append((path, data))
        for problem in problems:
            failed = True
            print(f"{path}: {problem}", file=sys.stderr)
    if failed:
        sys.exit(1)
    return sorted(sets, key=lambda pair: (sort_key(pair[1]["title"]), pair[1]["title_id"]))


def sort_key(title):
    """Letters and digits only, so that a leading space or bracket does not move a game to the top."""
    text = unicodedata.normalize("NFKC", title).casefold()
    return "".join(c for c in text if c.isalnum()) or text


def main(argv):
    if len(argv) < 2 or argv[1].startswith("-"):
        sys.exit(__doc__.strip())
    out = Path(argv[1])
    root = Path(__file__).resolve().parent.parent
    sets = collect([Path(arg) for arg in argv[2:]] or [root / "sets"])
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        sys.exit(f"{out}: is not an empty directory")
    # Everything is made before anything is written, so that a failure leaves no half a site.
    files = {"index.html": index_page([data for _, data in sets]).encode("utf-8"),
             ".nojekyll": b""}  # GitHub Pages would otherwise run the files through Jekyll
    listed = []
    for path, data in sets:
        files[f'{data["title_id"]}.html'] = set_page(data).encode("utf-8")
        files[f'sets/{data["title_id"]}.json'] = content = path.read_bytes()
        listed.append((data, content))
    files["index.json"] = index_json(listed).encode("utf-8")
    files["assets/favicon.svg"] = LOGO.encode("utf-8")
    for asset in sorted(ASSETS.iterdir()):
        if asset.suffix == ".md":
            continue
        files[f"assets/{asset.name}"] = asset.read_bytes()
    (out / "sets").mkdir(parents=True, exist_ok=True)
    (out / "assets").mkdir(exist_ok=True)
    for name, content in files.items():
        (out / name).write_bytes(content)
    print(f"{out}: {len(sets)} set(s), {sum(len(d['achievements']) for _, d in sets)} achievement(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
