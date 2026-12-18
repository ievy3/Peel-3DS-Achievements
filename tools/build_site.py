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
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402

SET_DIR = "/data/peel/achievements/sets"

STYLE = """
:root { color-scheme: light dark; --bg:#f6f6f4; --panel:#fff; --ink:#1b1c1f; --dim:#666a73; --line:#e2e2de; --accent:#b96a00; }
@media (prefers-color-scheme: dark) {
  :root { --bg:#17181c; --panel:#202125; --ink:#ececec; --dim:#9a9da6; --line:#2e3036; --accent:#f5a033; }
}
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--ink); font:16px/1.5 system-ui, -apple-system, "Segoe UI", "Noto Sans KR", sans-serif; }
main { max-width:860px; margin:0 auto; padding:28px 18px 60px; }
h1 { font-size:26px; margin:0 0 4px; overflow-wrap:anywhere; }
a { color:var(--accent); text-decoration:none; }
a:hover, a:focus-visible { text-decoration:underline; }
.dim { color:var(--dim); }
.small { font-size:14px; }
.id { font-family:ui-monospace, Consolas, monospace; font-size:14px; }
.top { display:flex; justify-content:space-between; align-items:baseline; gap:12px; margin-bottom:22px; }
.lang button { background:none; border:1px solid var(--line); color:var(--dim); border-radius:6px; padding:3px 9px; font:inherit; font-size:14px; cursor:pointer; }
.lang button[aria-pressed="true"] { color:var(--accent); border-color:var(--accent); }
input[type=search] { width:100%; padding:10px 12px; margin:18px 0 12px; border:1px solid var(--line); border-radius:8px; background:var(--panel); color:var(--ink); font:inherit; }
ul.list { list-style:none; margin:0; padding:0; }
ul.list > li { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:13px 16px; margin-bottom:9px; }
.row { display:flex; justify-content:space-between; gap:14px; align-items:baseline; }
.row > :first-child { min-width:0; overflow-wrap:anywhere; }
.name { font-weight:600; font-size:17px; }
.points { color:var(--accent); font-weight:600; white-space:nowrap; }
.desc { margin:3px 0 0; overflow-wrap:anywhere; }
details { margin-top:6px; }
summary { cursor:pointer; color:var(--dim); font-size:14px; }
code { display:block; margin-top:5px; padding:8px 10px; background:var(--bg); border-radius:6px; font:13px/1.45 ui-monospace, Consolas, monospace; overflow-wrap:anywhere; }
.box { background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:13px 16px; margin:16px 0 22px; }
.box p { margin:0 0 6px; } .box p:last-child { margin:0; }
[hidden] { display:none !important; }
html[data-lang="ko"] [lang="en"], html[data-lang="en"] [lang="ko"] { display:none; }
"""

SCRIPT = """
(function () {
  var root = document.documentElement, key = "peel-ach-lang";
  function set(lang) {
    root.dataset.lang = lang;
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
  if (search) search.addEventListener("input", function () {
    var words = search.value.toLowerCase().split(/\\s+/).filter(Boolean), shown = 0;
    var items = document.querySelectorAll("#games > li");
    for (var i = 0; i < items.length; i++) {
      var text = items[i].dataset.find, hit = true;
      for (var j = 0; j < words.length; j++) if (text.indexOf(words[j]) < 0) hit = false;
      items[i].hidden = !hit;
      if (hit) shown++;
    }
    document.getElementById("none").hidden = shown > 0;
  });
})();
"""


def esc(value):
    return html.escape(str(value), quote=True)


def both(ko, en):
    """The same phrase in the two languages of the site; one of them is hidden by CSS."""
    return f'<span lang="ko">{ko}</span><span lang="en">{en}</span>'


def page(title, body):
    # data-lang="en" is what shows without JavaScript.
    return f"""<!DOCTYPE html>
<html lang="en" data-lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{esc(title)}</title>
<style>{STYLE}</style>
</head>
<body>
<main>
<div class="top">
<a href="index.html">Peel 3DS · {both("업적 세트", "Achievement sets")}</a>
<span class="lang"><button type="button" value="ko" aria-pressed="false">한국어</button> <button type="button" value="en" aria-pressed="true">English</button></span>
</div>
{body}
</main>
<script>{SCRIPT}</script>
</body>
</html>
"""


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def count_line(count, points):
    return both(f"업적 {count}개 · {points}점", f"{plural(count, 'achievement')} · {plural(points, 'point')}")


def index_page(sets):
    total = sum(len(data["achievements"]) for data in sets)
    rows = []
    for data in sets:
        items = data["achievements"]
        points = sum(item["points"] for item in items)
        find = f'{data["title"]} {data["title_id"]}'.lower()
        rows.append(
            f'<li data-find="{esc(find)}"><div class="row">'
            f'<a class="name" href="{esc(data["title_id"])}.html">{esc(data["title"])}</a>'
            f'<span class="points">{points}</span></div>'
            f'<div class="dim small"><span class="id">{esc(data["title_id"])}</span> · {count_line(len(items), points)}</div></li>'
        )
    if sets:
        listing = (
            '<input id="q" type="search" autocomplete="off" data-ko="게임 이름이나 타이틀 ID로 찾기" '
            'data-en="Find by game name or title ID" placeholder="Find by game name or title ID" '
            'aria-label="Find by game name or title ID">\n'
            f'<ul class="list" id="games">\n{chr(10).join(rows)}\n</ul>\n'
            f'<p id="none" class="dim" hidden>{both("찾는 게임이 없습니다.", "No game matches.")}</p>'
        )
    else:
        listing = f'<p class="dim">{both("아직 올라온 세트가 없습니다.", "There are no sets yet.")}</p>'
    body = (
        f'<h1>{both("업적 세트", "Achievement sets")}</h1>\n'
        f'<p class="dim">{both(f"게임 {len(sets)}개 · 업적 {total}개", f"{plural(len(sets), 'game')} · {plural(total, 'achievement')}")}</p>\n'
        f'<p class="dim small">{both("Peel 3DS에서 쓸 수 있는 업적 세트 목록입니다. 진행 상황은 기기에만 저장되며 이곳에는 없습니다.", "The achievement sets that exist for Peel 3DS. Progress stays on the device and is not shown here.")}</p>\n'
        f"{listing}"
    )
    return page("Peel 3DS achievement sets", body)


def set_page(data):
    items = data["achievements"]
    points = sum(item["points"] for item in items)
    title_id = esc(data["title_id"])
    facts = [f'<span class="id">{title_id}</span>', count_line(len(items), points)]
    if "revision" in data:
        facts.append(both(f'{esc(data["revision"])}판', f'revision {esc(data["revision"])}'))
    if data.get("authors"):
        names = esc(", ".join(data["authors"]))
        facts.append(both(f"만든 사람 {names}", f"by {names}"))
    rows = []
    for item in items:
        rows.append(
            f'<li><div class="row"><span class="name">{esc(item["title"])}</span>'
            f'<span class="points">{esc(item["points"])}</span></div>'
            f'<p class="desc dim">{esc(item["description"])}</p>'
            f'<details><summary>{both("조건식", "Trigger")}</summary><code>{esc(item["trigger"])}</code></details></li>'
        )
    body = (
        f'<h1>{esc(data["title"])}</h1>\n'
        f'<p class="dim small">{" · ".join(facts)}</p>\n'
        f'<div class="box small"><p><a href="sets/{title_id}.json" download>{title_id}.json</a></p>'
        f'<p class="dim">{both(f"이 파일을 SD 카드의 <span class=id>{SET_DIR}</span> 에 넣으면 게임을 시작할 때 읽습니다.", f"Put this file in <span class=id>{SET_DIR}</span> on the SD card. It is read when the game starts.")}</p></div>\n'
        f'<ul class="list">\n{chr(10).join(rows)}\n</ul>'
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
    sets, seen, failed = [], {}, False
    for path in files:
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
    return sorted(sets, key=lambda pair: (pair[1]["title"].casefold(), pair[1]["title_id"]))


def main(argv):
    if len(argv) < 2 or argv[1].startswith("-"):
        sys.exit(__doc__.strip())
    out = Path(argv[1])
    root = Path(__file__).resolve().parent.parent
    sets = collect([Path(arg) for arg in argv[2:]] or [root / "sets"])
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out}: is not empty")
    (out / "sets").mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(index_page([data for _, data in sets]), encoding="utf-8", newline="\n")
    for path, data in sets:
        (out / f'{data["title_id"]}.html').write_text(set_page(data), encoding="utf-8", newline="\n")
        shutil.copyfile(path, out / "sets" / f'{data["title_id"]}.json')
    # GitHub Pages would otherwise run the files through Jekyll.
    (out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"{out}: {len(sets)} set(s), {sum(len(d['achievements']) for _, d in sets)} achievement(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
