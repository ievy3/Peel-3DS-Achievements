#!/usr/bin/env python3
"""Checks the structure of achievement set files.

Usage: validate.py [FILE_OR_DIR ...]   (defaults to sets/ and examples/)

This catches malformed files without building anything. It does not parse trigger
expressions in depth; the engine's `peel-ach-check` tool does that.
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

FORMAT_VERSION = 1
MAX_TITLE = 64
MAX_AUTHORS = 16
MAX_REVISION = 0x7FFFFFFF
MAX_DESCRIPTION = 255
MAX_POINTS = 100
MAX_ACHIEVEMENTS = 500

TITLE_ID_RE = re.compile(r"^[0-9A-F]{16}$")
# Characters that can appear in an rcheevos trigger expression.
TRIGGER_RE = re.compile(r"^[0-9A-Za-z_:=<>!+\-*/&^%~.,$\[\](){} ]+$")

SET_KEYS = {"format", "title_id", "title", "revision", "authors", "achievements"}
SET_REQUIRED = {"format", "title_id", "title", "achievements"}
ACHIEVEMENT_KEYS = {"id", "title", "description", "points", "trigger"}


def is_int(value):
    # bool is a subclass of int in Python, and true/false are not numbers here.
    return isinstance(value, int) and not isinstance(value, bool)


BIDI_CONTROLS = set(range(0x202A, 0x202F)) | set(range(0x2066, 0x206A))


def text_problem(value, limit):
    """What is wrong with a piece of text that is shown to people, or None."""
    if not isinstance(value, str) or not value.strip():
        return "must be a non-empty string"
    if len(value) > limit:
        return f"is longer than {limit} characters"
    visible = False
    for character in value:
        category = unicodedata.category(character)
        if category in ("Cc", "Cs", "Zl", "Zp") or ord(character) in BIDI_CONTROLS:
            return f"contains a character that cannot be shown (U+{ord(character):04X})"
        if category != "Cf" and not character.isspace():
            visible = True
    return None if visible else "has nothing visible in it"


def check_text(problems, where, name, value, limit):
    problem = text_problem(value, limit)
    if problem:
        problems.append(f"{where}: \"{name}\" {problem}")


def check_set(path):
    """Returns a list of problems found in one file. Empty means the file is valid."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as error:  # ValueError covers bad JSON and bad UTF-8
        return [f"cannot read as JSON: {error}"]

    if not isinstance(data, dict):
        return ["the top level must be an object"]

    problems = []
    for key in sorted(SET_REQUIRED - data.keys()):
        problems.append(f"missing \"{key}\"")
    for key in sorted(data.keys() - SET_KEYS):
        problems.append(f"unknown key \"{key}\"")

    if "format" in data and data["format"] != FORMAT_VERSION:
        problems.append(f"\"format\" must be {FORMAT_VERSION}")

    title_id = data.get("title_id")
    if "title_id" in data:
        if not isinstance(title_id, str) or not TITLE_ID_RE.fullmatch(title_id):
            problems.append("\"title_id\" must be 16 upper-case hexadecimal digits")
        elif path.stem != title_id:
            problems.append(f"file name must be {title_id}.json to match \"title_id\"")

    if "title" in data:
        check_text(problems, "set", "title", data["title"], MAX_TITLE)

    if "revision" in data and (not is_int(data["revision"]) or not 1 <= data["revision"] <= MAX_REVISION):
        problems.append("\"revision\" must be a whole number of 1 or more")

    if "authors" in data:
        authors = data["authors"]
        if not isinstance(authors, list) or len(authors) > MAX_AUTHORS:
            problems.append(f"\"authors\" must be a list of at most {MAX_AUTHORS} names")
        else:
            for author in authors:
                check_text(problems, "set", "authors", author, MAX_TITLE)

    achievements = data.get("achievements")
    if "achievements" in data:
        if not isinstance(achievements, list) or not achievements:
            problems.append("\"achievements\" must be a non-empty list")
        elif len(achievements) > MAX_ACHIEVEMENTS:
            problems.append(f"more than {MAX_ACHIEVEMENTS} achievements")
        else:
            problems.extend(check_achievements(achievements))

    return problems


def check_achievements(achievements):
    problems = []
    seen_ids = set()
    for index, achievement in enumerate(achievements):
        where = f"achievement #{index + 1}"
        if not isinstance(achievement, dict):
            problems.append(f"{where}: must be an object")
            continue

        for key in sorted(ACHIEVEMENT_KEYS - achievement.keys()):
            problems.append(f"{where}: missing \"{key}\"")
        for key in sorted(achievement.keys() - ACHIEVEMENT_KEYS):
            problems.append(f"{where}: unknown key \"{key}\"")

        if "id" in achievement:
            identifier = achievement["id"]
            if not is_int(identifier) or not 1 <= identifier <= 0x7FFFFFFF:
                problems.append(f"{where}: \"id\" must be a whole number of 1 or more")
            elif identifier in seen_ids:
                problems.append(f"{where}: \"id\" {identifier} is used more than once")
            else:
                seen_ids.add(identifier)

        if "title" in achievement:
            check_text(problems, where, "title", achievement["title"], MAX_TITLE)
        if "description" in achievement:
            check_text(
                problems, where, "description", achievement["description"], MAX_DESCRIPTION
            )

        if "points" in achievement:
            points = achievement["points"]
            if not is_int(points) or not 0 <= points <= MAX_POINTS:
                problems.append(f"{where}: \"points\" must be between 0 and {MAX_POINTS}")

        if "trigger" in achievement:
            trigger = achievement["trigger"]
            if not isinstance(trigger, str) or not trigger:
                problems.append(f"{where}: \"trigger\" must be a non-empty string")
            elif not TRIGGER_RE.fullmatch(trigger):
                problems.append(f"{where}: \"trigger\" contains characters a trigger cannot have")

    return problems


def collect(arguments):
    root = Path(__file__).resolve().parent.parent
    targets = [Path(argument) for argument in arguments] or [root / "sets", root / "examples"]
    files = []
    for target in targets:
        if target.is_dir():
            files.extend(sorted(target.glob("*.json")))
        else:
            files.append(target)
    return files


def main(arguments):
    files = collect(arguments)
    failed = 0
    for path in files:
        problems = check_set(path)
        if problems:
            failed += 1
            print(f"FAIL {path}")
            for problem in problems:
                print(f"  - {problem}")
        else:
            print(f"ok   {path}")

    print(f"{len(files)} file(s) checked, {failed} with problems")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
