#!/usr/bin/env python3
"""Writes the draft set for Pokémon Ultra Moon, cartridge version 1.0.

Usage: ultra_moon.py [OUT_FILE]   (defaults to drafts/00040000001B5100.json)

The triggers are long and repeat themselves, so they are made here from the offsets that
docs/games/ultra-moon.md explains. Change an offset here, run this, and raise REVISION.
"""

import json
import sys
from pathlib import Path

TITLE_ID = "00040000001B5100"
REVISION = 2

# base = [[[[0x0066F3DC] + 0x1C] + 0x24] + 0x04]: where the save starts in memory on 1.0.
STEPS = (0x0066F3DC, 0x1C, 0x24, 0x04)
CHAIN = "".join(f"I:0xX{step:08x}_" for step in STEPS)
REMEMBER = "".join(f"I:0xX{step:08x}_" for step in STEPS[:-1]) + f"K:0xX{STEPS[-1]:08x}_"

# Starts of the blocks, from base.
MY_ITEM, MY_STATUS, MISC, BOX_LAYOUT = 0x000C, 0x0EF0, 0x38E4, 0x3B9C
FESTA, NURSERY = 0x4F338, 0x696E8

ULTRA_MOON = 33                      # MyStatus + 0x04 says which game the save is of
GAME = f"0xH{MY_STATUS + 0x04:08x}={ULTRA_MOON}"
BITS = "MNOPQRST"                    # the letters rcheevos gives bits 0 to 7 of a byte


def bit(offset, number):
    return f"0x{BITS[number % 8]}{offset + number // 8:08x}"


def when(*conditions):
    """All of these, and the save is of Ultra Moon."""
    return CHAIN + GAME + "".join(f"_{CHAIN}{condition}" for condition in conditions)


def reach(value, target):
    """The value is at least the target, shown as progress; no progress without the right save."""
    return f"{CHAIN}Q:{GAME}_{CHAIN}M:{value}>={target}"


def count(pouch, slots, target):
    """At least `target` slots of a pouch whose items are held once at most hold one.

    Bit 10 of a slot is the lowest bit of how many there are. Every slot is looked at, so it
    does not matter where in the pouch the game puts an item.
    """
    first = MY_ITEM + pouch
    reads = [bit(first + 4 * slot, 10) for slot in range(slots)]
    terms = [f"I:{{recall}}_A:{read}" for read in reads[:-1]] + [f"I:{{recall}}_M:{reads[-1]}>={target}"]
    return f"{REMEMBER}I:{{recall}}_Q:{GAME}_" + "_".join(terms)


STAMPS = (  # Trainer Passport: stamp n is bit n + 4 of the 32 bits at Misc + 0x08
    ("Official Pokémon Trainer", 5), ("Melemele Trial Completion", 10), ("Akala Trial Completion", 10),
    ("Ula'ula Trial Completion", 10), ("Poni Trial Completion", 10), ("Island Challenge Completion", 25),
    ("Melemele Pokédex Completion", 25), ("Akala Pokédex Completion", 25), ("Ula'ula Pokédex Completion", 25),
    ("Poni Pokédex Completion", 25), ("Alola Pokédex Completion", 50), ("50 Consecutive Single Battle Wins", 25),
    ("50 Consecutive Double Battle Wins", 25), ("50 Consecutive Multi Battle Wins", 25), ("Poké Finder Pro", 10),
)
Z_CRYSTALS, TMS = (0xD70, 35), (0x9C4, 108)           # pouch in MyItem, slots
MONEY, BP = f"0xX{MISC + 0x04:08x}", f"0xX{MISC + 0x11C:08x}"
RANK, BOXES = f"0x {FESTA + 0x53A:08x}", f"0xH{BOX_LAYOUT + 0x5E1:08x}"


def achievements():
    yield 1, "Z-Power", "Be able to use Z-Moves.", 5, when(bit(MY_STATUS + 0x78, 1) + "=1")
    yield 2, "Beyond Evolution", "Be able to use Mega Evolution.", 10, when(bit(MY_STATUS + 0x78, 0) + "=1")
    for number, (name, points) in enumerate(STAMPS):
        yield (3 + number, name, f'Have the "{name}" stamp in your Trainer Passport.', points,
               when(bit(MISC + 0x08, number + 4) + "=1"))
    yield 18, "Pocket Money", "Hold 100,000 Poké Dollars.", 5, reach(MONEY, 100000)
    yield 19, "Millionaire", "Hold 1,000,000 Poké Dollars.", 10, reach(MONEY, 1000000)
    yield 20, "Battle Points", "Hold 100 BP.", 10, reach(BP, 100)
    yield 21, "First Crystal", "Have a Z-Crystal in your Bag.", 5, count(*Z_CRYSTALS, 1)
    yield 22, "Crystal Collector", "Have 10 different Z-Crystals in your Bag.", 10, count(*Z_CRYSTALS, 10)
    yield 23, "Eighteen Crystals", "Have 18 different Z-Crystals in your Bag.", 10, count(*Z_CRYSTALS, 18)
    yield 24, "Crystal Hoard", "Have 25 different Z-Crystals in your Bag.", 25, count(*Z_CRYSTALS, 25)
    yield 25, "Technical", "Have 25 different TMs in your Bag.", 5, count(*TMS, 25)
    yield 26, "Well Taught", "Have 50 different TMs in your Bag.", 10, count(*TMS, 50)
    yield 27, "Every Move", "Have all 100 TMs in your Bag.", 25, count(*TMS, 100)
    yield 28, "Plaza Regular", "Reach Rank 10 in Festival Plaza.", 5, reach(RANK, 10)
    yield 29, "Plaza Star", "Reach Rank 30 in Festival Plaza.", 10, reach(RANK, 30)
    yield 30, "More Room", "Have 16 Boxes in the PC.", 5, reach(BOXES, 16)
    yield 31, "All the Room", "Have all 32 Boxes in the PC.", 10, reach(BOXES, 32)
    yield (32, "Surf's Up", "Have a Mantine Surf score on all four beaches.", 5,
           when(*(f"0xX{MISC + 0x138 + 4 * beach:08x}>0" for beach in range(4))))
    yield 33, "An Egg!", "Have an Egg waiting at the Pokémon Nursery.", 3, when(f"0xH{NURSERY + 0x1D8:08x}=1")
    yield 34, "Rich", "Hold 9,999,999 Poké Dollars.", 25, reach(MONEY, 9999999)
    yield 35, "Battle Veteran", "Hold 1,000 BP.", 25, reach(BP, 1000)


def main(arguments):
    out = Path(arguments[0]) if arguments else Path(__file__).resolve().parents[2] / "drafts" / f"{TITLE_ID}.json"
    data = {
        "format": 1, "title_id": TITLE_ID, "title": "Pokémon Ultra Moon", "revision": REVISION, "authors": ["ievy3"],
        "achievements": [dict(zip(("id", "title", "description", "points", "trigger"), row)) for row in achievements()],
    }
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{out}: {len(data['achievements'])} achievement(s), {sum(a['points'] for a in data['achievements'])} point(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
