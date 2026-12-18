#!/usr/bin/env python3
"""Checks build_site.py: what it writes, that set text can not become markup, and what it refuses."""

import json
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
REPO = "https://github.com/ievy3/Peel-3DS-Achievements"
HOSTILE = {
    "format": 1,
    "title_id": "00040000000BAD00",
    "title": "</title><script>alert(1)</script> & x\" onmouseover=\"alert(3) 'q'",
    "authors": ["a<b>", "c\"d"],
    "achievements": [
        {"id": 1, "title": "<img src=x onerror=alert(1)>", "description": "</p></li><script>alert(2)</script>",
         "points": 5, "trigger": "0xH08012340<5_0xX08012344>=100"},
    ],
}


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.scripts, self.handlers, self.links, self.images = [], 0, 0, [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.scripts += tag == "script"
        self.handlers += sum(name.startswith("on") for name, _ in attrs)
        self.links += [value for name, value in attrs if name in ("href", "src")]
        if tag == "img":
            self.images += [value for name, value in attrs if name == "src"]


def build(out, *sources):
    return subprocess.run([sys.executable, str(TOOLS / "build_site.py"), str(out), *map(str, sources)],
                          capture_output=True, text=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        source = tmp / "in"
        source.mkdir()
        (source / "00040000000BAD00.json").write_text(json.dumps(HOSTILE), encoding="utf-8")
        out = tmp / "site"
        run = build(out, source, TOOLS.parent / "examples")
        assert run.returncode == 0, run.stderr
        names = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
        assets = sorted([f"assets/{p.name}" for p in (TOOLS.parent / "site-assets").iterdir() if p.suffix != ".md"]
                        + ["assets/favicon.svg"])
        assert assets and [n for n in names if n.startswith("assets/")] == assets, names
        assert [n for n in names if not n.startswith("assets/")] == [
            ".nojekyll", "00040000000BAD00.html", "0004000000FFFF00.html", "index.html",
            "sets/00040000000BAD00.json", "sets/0004000000FFFF00.json"], names
        assert json.loads((out / "sets/00040000000BAD00.json").read_text(encoding="utf-8")) == HOSTILE
        for name in names:
            if not name.endswith(".html"):
                continue
            text = (out / name).read_text(encoding="utf-8")
            tags = Tags()
            tags.feed(text)
            # One script (the site's own), no event handlers, only the site's own pictures, and every link stays in the site.
            assert tags.scripts == 1 and not tags.handlers, name
            assert all(src.startswith("assets/") for src in tags.images), (name, tags.images)
            outside = 0
            for link in tags.links:
                if link == REPO or link.startswith(REPO + "/"):   # the project's own repository, and nothing else
                    outside += 1
                    continue
                target, _, part = link.partition("#")
                if not target:                                    # a picture drawn in the same page
                    assert f'id="{part}"' in text, (name, link)
                    continue
                assert ":" not in link and not link.startswith("/") and ".." not in link, (name, link)
                assert (out / target).is_file(), (name, link)
                assert not part or f'id="{part}"' in (out / target).read_text(encoding="utf-8"), (name, link)
            assert outside, name
        index = (out / "index.html").read_text(encoding="utf-8")
        assert "Example Game" in index and "&lt;script&gt;alert(1)&lt;/script&gt;" in index
        assert 'x&quot; onmouseover=&quot;alert(3)' in index
        page = (out / "00040000000BAD00.html").read_text(encoding="utf-8")
        assert "0xH08012340&lt;5_0xX08012344&gt;=100" in page and "a&lt;b&gt;" in page

        assert build(out, source).returncode == 1            # never writes into a directory that has files
        empty = tmp / "empty"
        run = build(empty, tmp / "nothing-here")
        assert run.returncode == 1 and not empty.exists(), run.stderr
        (tmp / "none").mkdir()
        assert build(empty, tmp / "none").returncode == 0 and "no sets yet" in (empty / "index.html").read_text(encoding="utf-8")
        bad = tmp / "bad"
        bad.mkdir()
        (bad / "0004000000FFFF00.json").write_text('{"format": 1}', encoding="utf-8")
        run = build(tmp / "site2", bad)
        assert run.returncode == 1 and "missing" in run.stderr and not (tmp / "site2").exists(), run.stderr
        assert build(tmp / "site4", source, source / "00040000000BAD00.json").returncode == 0   # the same file twice is one set
        (tmp / "file").write_text("x", encoding="utf-8")
        assert build(tmp / "file", source).returncode == 1
        for number, (key, value) in enumerate([("title", "\u200b"), ("title", "a\u202eb"), ("authors", ["\ud800x"]),
                                              ("title_id", "00040000000BAD00\n"), ("revision", 2 ** 40), ("authors", ["a" * 65])]):
            case = tmp / f"case{number}"
            case.mkdir()
            (case / "00040000000BAD00.json").write_text(json.dumps({**HOSTILE, key: value}), encoding="utf-8")
            run = build(tmp / f"out{number}", case)
            assert run.returncode == 1 and "Traceback" not in run.stderr and not (tmp / f"out{number}").exists(), (key, run.stderr)
        twice = tmp / "twice"
        twice.mkdir()
        (twice / "0004000000FFFF00.json").write_text((TOOLS.parent / "examples/0004000000FFFF00.json").read_text(encoding="utf-8"), encoding="utf-8")
        run = build(tmp / "site3", twice, TOOLS.parent / "examples")
        assert run.returncode == 1 and "same title" in run.stderr, run.stderr
    print("PASS build_site")


if __name__ == "__main__":
    main()
