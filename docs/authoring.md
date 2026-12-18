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

Start from what is already known about the game: cheat code collections such as
[CTRPF-AR-CHEAT-CODES](https://github.com/JourneyOver/CTRPF-AR-CHEAT-CODES) and
[Sharkive](https://github.com/FlagBrew/Sharkive) have a file per title ID, and the address in
a code for money or lives is the address of that value. Save editors document what lies around
it. [The notes on Pokémon Ultra Moon](games/ultra-moon.md) show how far that gets.

To look at memory yourself, turn on the RPC server in Azahar's settings and use its
`dist/scripting/AzaharRPC.py`, which reads the game's memory by address:

1. Read a range and note where the current value, such as your coin count, occurs.
2. Change the value in the game and look again among those places.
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
`/data/peel/achievements/sets/<TITLE_ID>.json` when the game starts. Copy your file there
yourself: that build can fetch a set from the game's tools in the library, but only one that
is already in `sets/` and on the site. Without that build, the only automated check is the
trigger parse done by `peel-ach-check`.

## Good practice

- Keep IDs stable. See [the format](format.md#achievement-fields).
- Keep descriptions exact enough that a player knows what to do.
- Do not put story spoilers in titles of achievements the player sees before earning them.
