# Making a set

> This guide is a first draft. The steps for finding addresses have not been tried on a real
> game with this project yet.

## What you need

- The game, running in desktop [Azahar](https://azahar-emu.org/). Addresses are found on a PC,
  not on the handheld.
- The title ID of your copy. It is the name of the game's folder under `title/`, and Azahar
  shows it in the game's properties.
- A copy of this repository, with Python 3 for the checker.

## 1. Find where the game keeps a value

Azahar's cheat search (**Emulation → Cheats → Search**) finds addresses the usual way:

1. Search for the current value, such as your coin count.
2. Change the value in the game and search again among the results.
3. Repeat until a few addresses are left.

Restart the game and check whether the address still holds the value. If it does, use it
directly. If it moved, the value lives in memory the game allocates as it runs, and you need a
pointer: a fixed address that holds the current location. Search for the address you found as
a 32-bit value to find one, then use the `I:` form described in [the format](format.md#triggers).

## 2. Write the trigger

Prefer conditions that describe an event over ones that describe a state:

- `d0xH08012340=0_0xH08012340=1` unlocks when the flag *changes* from 0 to 1.
- `0xH08012340=1` unlocks whenever the flag *is* 1, including when the player loads a save
  made after that point.

Guard against values that are briefly wrong while the game loads, for example by also
requiring an "in game" flag.

## 3. Add the file

Copy `examples/0004000000FFFF00.json` to `sets/<TITLE_ID>.json`, fill it in, then run:

```sh
python3 tools/validate.py
```

## 4. Test it

Check each achievement both ways: that it unlocks when it should, and that it stays locked
when you get close without meeting the condition. The development build of
Peel 3DS (branch `achievements`, not in a release) reads
`/data/peel/achievements/sets/<TITLE_ID>.json` when the game starts. Without it, the only
automated check is the trigger parse done by `peel-ach-check`.

## Good practice

- Keep IDs stable. See [the format](format.md#achievement-fields).
- Keep descriptions exact enough that a player knows what to do.
- Do not put story spoilers in titles of achievements the player sees before earning them.
