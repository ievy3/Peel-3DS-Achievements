#!/usr/bin/env python3
"""Builds a small static site that lists the achievement sets.

Usage: build_site.py OUT_DIR [SET_FILE_OR_DIR ...]   (defaults to sets/)

One page lists the games, one page per game lists its achievements, and the set files are
copied next to them so that they can be downloaded. The site shows what exists; it knows
nothing about anybody's progress. Files that validate.py rejects stop the build.

Standard library only. Every string from a set is escaped before it reaches a page.
"""

import html
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402

SET_DIR = "/data/peel/achievements/sets"
ASSETS = Path(__file__).resolve().parent.parent / "site-assets"  # pictures made for the site

STYLE = """
:root { color-scheme: dark; --bg:#0e0f12; --panel:#17191e; --raise:#1e2127; --line:#272a32; --ink:#f2f2f3; --dim:#a0a4ae; --accent:#ffa233; --on-accent:#1a1204; --glow:rgba(255,162,51,.13); }
@media (prefers-color-scheme: light) {
  :root { color-scheme: light; --bg:#f3f2ef; --panel:#ffffff; --raise:#f7f6f3; --line:#e3e1dc; --ink:#17181b; --dim:#5b5f69; --accent:#a35a00; --on-accent:#ffffff; --glow:rgba(255,150,30,.16); }
}
* { box-sizing:border-box; }
html { -webkit-text-size-adjust:100%; }
body { margin:0; min-height:100vh; display:flex; flex-direction:column; background:var(--bg) radial-gradient(900px 420px at 50% -120px, var(--glow), transparent 70%) no-repeat; color:var(--ink);
  font:16px/1.55 "Pretendard Variable", Pretendard, Inter, system-ui, -apple-system, "Segoe UI", "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", sans-serif; }
a { color:inherit; text-decoration:none; }
:focus-visible { outline:2px solid var(--accent); outline-offset:3px; border-radius:6px; }
.wrap { max-width:1040px; margin:0 auto; padding:0 20px; }
.bar { display:flex; align-items:center; justify-content:space-between; gap:12px; height:64px; }
.brand { display:flex; align-items:center; gap:10px; font-weight:700; letter-spacing:-.01em; }
.mark { width:34px; height:34px; display:block; }
.lang { display:flex; padding:3px; border-radius:999px; background:var(--panel); border:1px solid var(--line); }
.lang button { border:0; background:none; color:var(--dim); font:inherit; font-size:13px; font-weight:600; padding:5px 12px; border-radius:999px; cursor:pointer; }
.lang button[aria-pressed="true"] { background:var(--raise); color:var(--ink); box-shadow:0 0 0 1px var(--line); }
main { flex:1; width:100%; padding-top:20px; padding-bottom:80px; }
header.wrap { width:100%; }
h1 { margin:0; font-size:clamp(30px, 6vw, 46px); line-height:1.12; letter-spacing:-.03em; font-weight:800; overflow-wrap:anywhere; }
.lead { margin:12px 0 0; max-width:560px; color:var(--dim); font-size:17px; }
.banner { position:relative; overflow:hidden; border-radius:26px; padding:clamp(26px, 5vw, 52px); min-height:330px; display:flex; flex-direction:column; justify-content:center;
  color:#f4f4f5; background:#12131a url(assets/hero.webp) right center / auto 118% no-repeat; border:1px solid rgba(255,255,255,.07); }
.banner::before { content:""; position:absolute; inset:0; background:linear-gradient(90deg, #12131a 0%, rgba(18,19,26,.85) 30%, rgba(18,19,26,0) 58%); }
.banner > * { position:relative; }
.banner .lead { color:#b9bcc6; max-width:400px; }
.banner .stats li { background:rgba(255,255,255,.07); border-color:rgba(255,255,255,.1); backdrop-filter:blur(8px); -webkit-backdrop-filter:blur(8px); }
.banner .stats span { color:#b9bcc6; }
.banner .stats b { color:#ffb14f; }
.stats { display:flex; flex-wrap:wrap; gap:10px; margin:26px 0 0; padding:0; list-style:none; }
.stats li { min-width:112px; padding:12px 16px; border-radius:14px; background:var(--panel); border:1px solid var(--line); }
.stats b { display:block; font-size:24px; line-height:1.15; letter-spacing:-.02em; font-variant-numeric:tabular-nums; }
.stats span { color:var(--dim); font-size:13px; }
.find { position:relative; margin:30px 0 18px; }
.find svg { position:absolute; left:16px; top:50%; width:18px; height:18px; margin-top:-9px; color:var(--dim); pointer-events:none; }
.find input { width:100%; height:52px; padding:0 16px 0 46px; border-radius:14px; border:1px solid var(--line); background:var(--panel); color:var(--ink); font:inherit; }
.find input::placeholder { color:var(--dim); }
.find input:focus { outline:none; border-color:var(--accent); box-shadow:0 0 0 3px var(--glow); }
.grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(280px, 1fr)); gap:14px; margin:0; padding:0; list-style:none; }
.card { display:flex; gap:14px; align-items:center; height:100%; padding:16px; border-radius:18px; background:var(--panel); border:1px solid var(--line); transition:transform .15s, border-color .15s, background .15s; }
.card:hover { transform:translateY(-2px); border-color:var(--accent); background:var(--raise); }
.tile { flex:none; display:grid; place-items:center; width:60px; height:60px; border-radius:16px; color:#fff; font-size:26px; font-weight:800; line-height:1;
  background:url(assets/tile.webp) center / cover, linear-gradient(140deg, hsl(var(--h) 66% 50%), hsl(calc(var(--h) + 42) 70% 32%)); background-blend-mode:multiply;
  text-shadow:0 2px 6px rgba(0,0,0,.3); box-shadow:inset 0 1px 0 rgba(255,255,255,.25), 0 6px 16px -8px hsl(var(--h) 70% 30%); }
.tile.big { width:92px; height:92px; border-radius:24px; font-size:42px; }
.grow { min-width:0; flex:1; }
.name { display:block; font-weight:700; font-size:17px; line-height:1.3; letter-spacing:-.01em; overflow-wrap:anywhere; }
.id { font-family:ui-monospace, "SF Mono", Consolas, monospace; font-size:12.5px; color:var(--dim); overflow-wrap:anywhere; }
.meta { display:flex; flex-wrap:wrap; align-items:center; gap:6px 10px; margin-top:7px; color:var(--dim); font-size:13.5px; }
.pill { display:inline-flex; align-items:center; gap:5px; padding:2px 9px 2px 7px; border-radius:999px; background:var(--glow); color:var(--accent); font-weight:700; font-size:13px; white-space:nowrap; font-variant-numeric:tabular-nums; }
.pill svg { width:13px; height:13px; }
.chip { padding:2px 10px; border-radius:999px; border:1px solid var(--line); background:var(--panel); color:var(--dim); font-size:13px; overflow-wrap:anywhere; }
.empty { margin:26px 0 0; padding:34px 20px; border-radius:18px; border:1px dashed var(--line); color:var(--dim); text-align:center; }
.back { display:inline-flex; align-items:center; gap:6px; margin-bottom:22px; color:var(--dim); font-size:14px; font-weight:600; }
.back:hover { color:var(--ink); }
.back svg { width:15px; height:15px; }
.hero { display:flex; gap:20px; align-items:center; }
.hero h1 { font-size:clamp(26px, 5vw, 38px); }
.get { display:flex; flex-wrap:wrap; align-items:center; gap:14px 18px; margin:26px 0 34px; padding:16px 18px; border-radius:18px; background:var(--panel); border:1px solid var(--line); }
.button { display:inline-flex; align-items:center; gap:8px; height:44px; padding:0 18px; border-radius:12px; background:var(--accent); color:var(--on-accent); font-weight:700; white-space:nowrap; }
.button:hover { filter:brightness(1.08); }
.button svg { width:17px; height:17px; }
.get p { flex:1; min-width:220px; margin:0; color:var(--dim); font-size:14px; }
.get code { font-family:ui-monospace, "SF Mono", Consolas, monospace; font-size:13px; color:var(--ink); overflow-wrap:anywhere; }
h2 { margin:0 0 12px; font-size:13px; font-weight:700; letter-spacing:.08em; text-transform:uppercase; color:var(--dim); }
.items { margin:0; padding:0; list-style:none; border-radius:18px; background:var(--panel); border:1px solid var(--line); overflow:hidden; }
.items > li { display:flex; gap:14px; padding:16px 18px; border-top:1px solid var(--line); }
.items > li:first-child { border-top:0; }
.medal { flex:none; width:48px; height:48px; margin-top:-2px; filter:drop-shadow(0 4px 6px rgba(0,0,0,.25)); }
.empty img { display:block; width:150px; height:150px; margin:0 auto 10px; }
.tiers { display:flex; flex-wrap:wrap; gap:6px 16px; margin:0 0 12px; padding:0; list-style:none; color:var(--dim); font-size:13px; }
.tiers li { display:flex; align-items:center; gap:5px; } .tiers img { width:22px; height:22px; }
.listhead { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:baseline; gap:6px 16px; }
.head { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; }
.desc { margin:3px 0 0; color:var(--dim); overflow-wrap:anywhere; }
details { margin-top:8px; }
summary { display:inline-block; cursor:pointer; color:var(--dim); font-size:13px; font-weight:600; list-style:none; }
summary::-webkit-details-marker { display:none; }
summary::before { content:"+ "; } details[open] summary::before { content:"\\2212  "; }
summary:hover { color:var(--ink); }
details code { display:block; margin-top:8px; padding:10px 12px; border-radius:10px; background:var(--bg); border:1px solid var(--line); font:12.5px/1.5 ui-monospace, "SF Mono", Consolas, monospace; overflow-wrap:anywhere; }
footer { padding:22px 0 40px; border-top:1px solid var(--line); color:var(--dim); font-size:13px; }
[hidden] { display:none !important; }
html:not(.js) .lang, html:not(.js) .find { display:none; }
html[data-lang="ko"] .en, html[data-lang="en"] .ko { display:none; }
@media (max-width:640px) { .banner { background-size:cover; background-position:72% center; min-height:0; } .banner::before { background:linear-gradient(90deg, rgba(18,19,26,.94) 0%, rgba(18,19,26,.78) 60%, rgba(18,19,26,.55) 100%); } }
@media (max-width:520px) { .hero { align-items:flex-start; } .tile.big { width:68px; height:68px; border-radius:18px; font-size:30px; } .lang button { padding:5px 9px; } }
@media (prefers-reduced-motion: reduce) { .card { transition:none; } .card:hover { transform:none; } }
"""

ICON = {
    "trophy": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 4h8v6a4 4 0 0 1-8 0z"/><path d="M8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 14v4M8.5 20h7"/></svg>',
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>',
    "down": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></svg>',
    "left": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 6l-6 6 6 6"/></svg>',
}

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
  set(saved === "ko" || saved === "en" ? saved : (navigator.language || "").toLowerCase().indexOf("ko") === 0 ? "ko" : "en");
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


def tile(data, big=False):
    """A coloured square with the first character of the title: there is no box art to show."""
    letter = next((c for c in data["title"] if c.isalnum()), "?").upper()
    hue = int(data["title_id"], 16) * 47 % 360
    return f'<span class="tile{" big" if big else ""}" style="--h:{hue}" aria-hidden="true">{esc(letter)}</span>'


TIERS = (("bronze", 5, "동", "Bronze"), ("silver", 25, "은", "Silver"), ("gold", None, "금", "Gold"))


def medal(points):
    """The picture beside an achievement goes by what it is worth."""
    name = next(name for name, limit, _, _ in TIERS if limit is None or points <= limit)
    return f'<img class="medal" src="assets/medal-{name}.webp" width="48" height="48" alt="" loading="lazy">'


def tiers():
    parts, low = [], 0
    for name, limit, ko, en in TIERS:
        span = f"{low}–{limit}" if limit is not None else f"{low}+"
        parts.append(f'<li><img src="assets/medal-{name}.webp" width="22" height="22" alt="">'
                     f'{both(f"{ko} {span}점", f"{en} {span} pts")}</li>')
        low = (limit or 0) + 1
    return f'<ul class="tiers">{"".join(parts)}</ul>'


def pill(points):
    return (f'<span class="pill">{ICON["trophy"]}{points:,}'
            f'<span class="ko" lang="ko">점</span><span class="en" lang="en">&nbsp;pts</span></span>')


def page(title, body):
    # data-lang="en" is what shows without JavaScript.
    return f"""<!DOCTYPE html>
<html lang="en" data-lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="color-scheme" content="dark light">
<title>{esc(title)}</title>
<link rel="icon" type="image/png" href="assets/favicon.png">
<style>{STYLE}</style>
</head>
<body>
<header class="wrap bar">
<a class="brand" href="index.html"><img class="mark" src="assets/logo.png" width="34" height="34" alt=""><span>Peel 3DS {both("업적", "Achievements")}</span></a>
<div class="lang" role="group" aria-label="Language"><button type="button" value="ko" aria-pressed="false">한국어</button><button type="button" value="en" aria-pressed="true">English</button></div>
</header>
<main class="wrap">
{body}
</main>
<footer><div class="wrap">{both("Peel 3DS용 업적 세트 목록입니다. 진행 상황은 기기에만 저장되며 이곳에는 없습니다.", "The achievement sets that exist for Peel 3DS. Progress stays on the device and is not shown here.")}</div></footer>
<script>{SCRIPT}</script>
</body>
</html>
"""


def index_page(sets):
    total = sum(len(data["achievements"]) for data in sets)
    points = sum(item["points"] for data in sets for item in data["achievements"])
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
        listing = (
            f'<div class="find">{ICON["search"]}<input id="q" type="search" autocomplete="off" '
            'data-ko="게임 이름이나 타이틀 ID로 찾기" data-en="Find by game name or title ID" '
            'placeholder="Find by game name or title ID" aria-label="Find by game name or title ID"></div>\n'
            f'<ul class="grid" id="games">\n{chr(10).join(cards)}\n</ul>\n'
            f'<p id="none" class="empty" hidden>{both("찾는 게임이 없습니다.", "No game matches.")}</p>'
        )
    else:
        listing = ('<p class="empty"><img src="assets/empty.webp" width="150" height="150" alt="">'
                   f'{both("아직 올라온 세트가 없습니다.", "There are no sets yet.")}</p>')
    body = (
        f'<section class="banner"><h1>{both("업적 세트", "Achievement sets")}</h1>\n'
        f'<p class="lead">{both("Peel 3DS에서 쓸 수 있는 게임별 업적을 찾아보세요.", "Browse the achievements made for each game on Peel 3DS.")}</p>\n'
        f'<ul class="stats"><li><b>{len(sets):,}</b>{both("게임", "Games")}</li>'
        f'<li><b>{total:,}</b>{both("업적", "Achievements")}</li>'
        f'<li><b>{points:,}</b>{both("점수", "Points")}</li></ul></section>\n'
        f"{listing}"
    )
    return page("Peel 3DS achievement sets", body)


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
            f'<li>{medal(item["points"])}<div class="grow">'
            f'<div class="head"><span class="name">{esc(item["title"])}</span>{pill(item["points"])}</div>'
            f'<p class="desc">{esc(item["description"])}</p>'
            f'<details><summary>{both("조건식 보기", "Show trigger")}</summary><code>{esc(item["trigger"])}</code></details>'
            f'</div></li>'
        )
    body = (
        f'<a class="back" href="index.html">{ICON["left"]}{both("모든 게임", "All games")}</a>\n'
        f'<div class="hero">{tile(data, big=True)}<div class="grow"><h1>{esc(data["title"])}</h1>'
        f'<div class="id">{title_id}</div><div class="meta">{"".join(chips)}</div></div></div>\n'
        f'<div class="get"><a class="button" href="sets/{title_id}.json" download>{ICON["down"]}{both("세트 받기", "Download set")}</a>'
        f'<p>{both(f"받은 파일을 SD 카드의 <code>{SET_DIR}</code> 폴더에 넣으세요. 게임을 시작할 때 읽습니다.", f"Put the file in <code>{SET_DIR}</code> on the SD card. It is read when the game starts.")}</p></div>\n'
        f'<div class="listhead"><h2>{both("업적", "Achievements")}</h2>{tiers()}</div>\n'
        f'<ul class="items">\n{chr(10).join(rows)}\n</ul>'
    )
    return page(f'{data["title"]} · Peel 3DS achievements', body)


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
    for path, data in sets:
        files[f'{data["title_id"]}.html'] = set_page(data).encode("utf-8")
        files[f'sets/{data["title_id"]}.json'] = path.read_bytes()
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
