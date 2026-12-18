# Set file format (version 1)

A set is one UTF-8 JSON file describing the achievements of one title. It lives in `sets/` and
is named after the title ID: `sets/0004000000030800.json`.

```json
{
  "format": 1,
  "title_id": "0004000000FFFF00",
  "title": "Example Game",
  "revision": 1,
  "authors": ["ievy3"],
  "achievements": [
    {
      "id": 1,
      "title": "First Steps",
      "description": "Finish the tutorial.",
      "points": 5,
      "trigger": "d0xH08012340=0_0xH08012340=1"
    }
  ]
}
```

## Set fields

| Field | Required | Meaning |
| --- | --- | --- |
| `format` | yes | Always `1`. An app ignores files whose format it does not know. |
| `title_id` | yes | The 16-digit title ID in upper-case hexadecimal. Must match the file name. |
| `title` | yes | Name of the game, up to 64 characters. |
| `achievements` | yes | The achievements, at least one and at most 500. |
| `revision` | no | Whole number, starting at 1. Raise it whenever the set changes. |
| `authors` | no | Names of the people who made the set: at most 16, each up to 64 characters. |

Each region of a game has its own title ID, and usually its own memory layout, so each needs
its own file.

## Achievement fields

All five are required.

| Field | Meaning |
| --- | --- |
| `id` | Whole number of 1 or more, unique within the set. |
| `title` | Up to 64 characters. |
| `description` | What the player has to do, up to 255 characters. |
| `points` | 0 to 100. |
| `trigger` | The condition that unlocks it. See below. |

**An ID is permanent.** Players' unlocks are stored by ID, so never reuse the ID of a deleted
achievement for a different one, and keep the ID when you only reword or fix an achievement.

No other fields are allowed.

## Triggers

`trigger` uses the [rcheevos trigger syntax](https://github.com/RetroAchievements/rcheevos/wiki/Triggers),
the same one RetroAchievements uses. Conditions are joined with `_`, and all of them must hold
on the same frame.

Memory is addressed as the game sees it: an address is a **virtual address of the application
process**, such as `0x08012340` in the heap or `0x00345678` in the program's own data.

| Example | Meaning |
| --- | --- |
| `0xH08012340=1` | The byte at `0x08012340` is 1 |
| `0x 08012340>=300` | The 16-bit value is at least 300 (note the space after `0x`) |
| `0xX08012344>=100` | The 32-bit value is at least 100 |
| `d0xH08012340=0_0xH08012340=1` | The byte was 0 on the previous frame and is 1 now |
| `0xH08012340=1.10.` | The byte has been 1 on 10 frames |
| `M:0xX08012344>=100` | As above, and shown to the player as progress (37/100) |
| `I:0xX08012350_0xH00000010=5` | Follow the pointer at `0x08012350`, then the byte 0x10 past it is 5 |

Memory that is not mapped reads as zero.

An achievement cannot unlock on the first frame it is checked: its trigger has to be false at
least once first. This keeps a set from unlocking everything when it is loaded into a game
that is already past those points.

## Checking a set

```sh
python3 tools/validate.py            # structure of every file in sets/ and examples/
./build/peel-ach-check sets/*.json   # also parses every trigger
```

Both run on every push and pull request.

## The list of sets (`index.json`)

`tools/build_site.py` writes `index.json` at the root of the site, from the files in `sets/`
only. The development build of Peel 3DS reads it to find the set of a game; nothing in this
repository reads it.

```json
{
  "format": 1,
  "sets": [
    {
      "title_id": "0004000000FFFF00",
      "title": "Example Game",
      "revision": 1,
      "achievements": 3,
      "points": 25,
      "file": "sets/0004000000FFFF00.json",
      "size": 663,
      "sha256": "<64 hexadecimal digits, lower case>"
    }
  ]
}
```

Entries are sorted by `title_id`, and `"sets"` is empty when there are none. `revision` is 1
for a set that has none. `achievements` is their number and `points` their sum. `file` is
always `sets/<TITLE_ID>.json`, relative to the list, and `size` and `sha256` are those of that
file exactly as the site serves it, which is byte for byte the file in `sets/`. An app installs
a set only when both match, and only when the revision in the list is higher than the one it
has.

## Progress files

The app stores what a player unlocked next to its other per-game data, not in this repository:

```json
{
  "format": 1,
  "title_id": "0004000000FFFF00",
  "unlocked": { "1": 1797552000 }
}
```

Keys are achievement IDs and values are unlock times in seconds since 1970 (UTC).
