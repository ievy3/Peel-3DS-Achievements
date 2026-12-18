# Pokémon Ultra Moon: notes for the set

Title ID `00040000001B5100`. The cartridge the draft was made for has the product code
`CTR-P-A2BA`.
Everything below was read from the sources in the last section on 2026-12-18. **None of it
has been tried in the running game with this project.** The draft set is
[`drafts/00040000001B5100.json`](../../drafts/00040000001B5100.json).

## Which version of the game

The addresses depend on the update that is installed. The draft is written for **version 1.0**
(a cartridge with no update), which is what the copy it was made for is.

| Version | How the save data is reached | Stated by |
| --- | --- | --- |
| 1.0 | Pointer chain from `0x0066F3DC` | Cheat codes labelled v1.0 |
| 1.1 | Fixed address `0x33011928` | Cheat codes labelled v1.1 |
| 1.2 | Fixed address `0x33011928` | Cheat codes labelled v1.1 & v1.2 (Mega Evolution, items), LiveHeX `UM_v120`. PKMN-NTR agrees but names no version |

Ultra Sun (`00040000001B5000`) uses the same addresses according to the same cheat database.

## Where the save data is while the game runs

The game keeps the save as one object on the linear heap. Call its start `base`.

- **1.1 and 1.2:** `base = 0x33011928`.
- **1.0:** `base = [[[[0x0066F3DC] + 0x1C] + 0x24] + 0x04]`, each `[...]` a 32-bit read. This
  is how the v1.0 cheat codes reach money and BP. The v1.0 item codes write to the fixed
  address `0x33011934` (`base + 0xC`), the same as in 1.1 and 1.2, so the chain very likely
  ends at `0x33011928` too. No source says so in words.

As a trigger, the chain is four `I:` steps in front of every condition:

```
I:0xX0066f3dc_I:0xX0000001c_I:0xX00000024_I:0xX00000004_0xX000038e8>=100000
```

`0x33xxxxxx` is the linear heap as newer games see it (it starts at `0x30000000`), and
`0x0066F3DC` is in the program's own data. Peel 3DS reads both.

### The object is not a copy of the save file

The blocks are in the same order as in the file, but packed differently: the distance between
a block in memory and the same block in the file is not constant. So an offset from the file
is only good **inside** a block whose start in memory is known.

| Block | Start in memory | From `base` | Start in the file | Known from |
| --- | --- | --- | --- | --- |
| MyItem (bag) | `0x33011934` | `+0x000C` | `0x00000` | Cheat codes (1.0, 1.1, 1.2), PKMN-NTR |
| MyStatus (trainer) | `0x33012818` | `+0x0EF0` | `0x01400` | PKMN-NTR, LiveHeX (1.2) |
| Party | `0x330128E4` | `+0x0FBC` | `0x01600` | PKMN-NTR, as a comment ("could also be") |
| Misc | `0x3301520C` | `+0x38E4` | `0x04400` | Money and BP in cheat codes and PKMN-NTR |
| Box layout | `0x330154C4` | `+0x3B9C` | `0x04C00` | PKMN-NTR |
| Box Pokémon | `0x33015AB0` | `+0x4188` | `0x05200` | PKMN-NTR, LiveHeX (1.2) |
| Festival Plaza data | `0x33060C60` | | `0x50E00` | PKMN-NTR |
| Nursery | `0x3307B010` | | `0x6BA00` | PKMN-NTR |

The Misc row is worked out from two fields: money is `Misc + 0x04` in PKHeX and `base + 0x38E8`
in the cheat codes; BP is `Misc + 0x11C` and `base + 0x3A00`. Both give `base + 0x38E4`.

**Not found yet:** the starts of EventWork (story flags), ZukanData (Pokédex), Record
(counters), PlayTime and the Battle Tree block. PKMN-NTR has a play time address,
`0x33F8127C`, which is outside this object and has no source for 1.0. EventWork and ZukanData lie between Party and
Misc; the room left over there is `0x60` bytes across five block borders, so they can be found
by reading memory, not by arithmetic. The Pokédex block starts with the 32-bit value
`0x2F120F17`, which is something to search for.

## What the draft uses

Every trigger first checks that the byte at `MyStatus + 0x04` is 33, the number of Ultra Moon
in the save, so that nothing is judged from memory that does not hold a save. In the three
achievements that show progress the check is a `Q:` condition, so that no progress is shown
either.

| Value | Where | Size | Source |
| --- | --- | --- | --- |
| Game (30 Sun, 31 Moon, 32 Ultra Sun, 33 Ultra Moon) | `MyStatus + 0x04` = `base + 0xEF4` | 8 bits | PKHeX `MyStatus7`, `GameVersion` |
| Mega Evolution unlocked | `MyStatus + 0x78` bit 0 = `base + 0xF68` | 1 bit | PKHeX `MyStatus7`, cheat code |
| Z-Moves unlocked | `MyStatus + 0x78` bit 1 | 1 bit | PKHeX `MyStatus7` |
| Money | `Misc + 0x04` = `base + 0x38E8` | 32 bits | PKHeX `Misc7`, cheat code |
| Trainer Passport stamps | `Misc + 0x08` = `base + 0x38EC`, bits 4 to 18 | 15 bits | PKHeX `Misc7`, `Stamp7` |
| BP | `Misc + 0x11C` = `base + 0x3A00` | 32 bits | PKHeX `Misc7`, cheat code (writes 16 bits) |

Stamp `n` is bit `n + 4` of the 32-bit value, so:

| Stamp | Name in PKHeX | Byte | Bit | Trigger reads |
| --- | --- | --- | --- | --- |
| 0 | OfficialPokemonTrainer | `base + 0x38EC` | 4 | `0xQ000038ec` |
| 1 | MelemeleTrialCompletion | `base + 0x38EC` | 5 | `0xR000038ec` |
| 2 | AkalaTrialCompletion | `base + 0x38EC` | 6 | `0xS000038ec` |
| 3 | UlaulaTrialCompletion | `base + 0x38EC` | 7 | `0xT000038ec` |
| 4 | PoniTrialCompletion | `base + 0x38ED` | 0 | `0xM000038ed` |
| 5 | IslandChallengeCompletion | `base + 0x38ED` | 1 | `0xN000038ed` |
| 6 | MelemelePokedexCompletion | `base + 0x38ED` | 2 | `0xO000038ed` |
| 7 | AkalaPokedexCompletion | `base + 0x38ED` | 3 | `0xP000038ed` |
| 8 | UlaulaPokedexCompletion | `base + 0x38ED` | 4 | `0xQ000038ed` |
| 9 | PoniPokedexCompletion | `base + 0x38ED` | 5 | `0xR000038ed` |
| 10 | AlolaPokedexCompletion | `base + 0x38ED` | 6 | `0xS000038ed` |
| 11 | ConsecutiveSingleBattleWins50 | `base + 0x38ED` | 7 | `0xT000038ed` |
| 12 | ConsecutiveDoubleBattleWins50 | `base + 0x38EE` | 0 | `0xM000038ee` |
| 13 | ConsecutiveMultiBattleWins50 | `base + 0x38EE` | 1 | `0xN000038ee` |
| 14 | PokeFinderPro | `base + 0x38EE` | 2 | `0xO000038ee` |

The draft's triggers describe a state, not an event: loading a save that already has a stamp
unlocks its achievement. That needs the trigger to have been false once before, as
[the format](../format.md#triggers) says, which is the case when the byte at `base + 0xEF4` is
not 33, or the chain leads nowhere, before a save is loaded. Whether it is, is the second thing
to check below.

BP is read as 32 bits, as PKHeX stores it. The cheat code writes 16.

## What to check first, in the game

1. Read `[[[[0x0066F3DC] + 0x1C] + 0x24] + 0x04]` and see whether it is `0x33011928`.
2. Read the byte at `base + 0xEF4`: it should be 33 once a save is loaded. Note what it is on
   the title screen.
3. Compare the 32-bit value at `base + 0x38E8` with the money shown in the game.
4. Compare the 16-bit values at `0x33012818` and `0x3301281A` with the trainer ID and secret ID.

On a PC this can be done with desktop Azahar and its scripting interface: turn on the RPC
server in the settings, then use `dist/scripting/AzaharRPC.py` (`process_list`, `set_process`,
`read_memory(address, size)`). The cheat files of the databases below can be put in Azahar's
`cheats/00040000001B5100.txt` to see whether a v1.0 code does what its name says.

## For later achievements, once the blocks are found

Offsets inside the block; the block's start in memory is still unknown.

**EventWork** (`0x01E00` in the file): 1000 16-bit work values at `+ 2 * i`, then 4960 flags
from `+ 0x7D0`: flag `n` is byte `0x7D0 + n / 8`, bit `n % 8`.

| What | Flag or work | Source |
| --- | --- | --- |
| Champion of Alola | flag 4060 (`SYS_FLAG_GAME_CLEAR`) | PKHeX |
| Solgaleo or Lunala caught | flag 1627 | PKHeX |
| Necrozma caught | flag 1552 | PKHeX |
| Articuno, Zapdos, Moltres, Mewtwo caught | flags 4420 to 4423 | PKHeX |
| Yveltal caught | flag 4425 (4424 is Xerneas, in Ultra Sun) | PKHeX |
| Other legendary Pokémon caught | flags 4260 to 4290. Those the list marks `(US)` are never set in Ultra Moon | PKHeX |
| Tapu Koko, Lele, Bulu, Fini | works 432, 433, 434, 404 (captured is 5, 3, 3, 5) | PKHeX |
| Totem Stickers collected | work 169 (count), works 198 to 297 (each, 2 = received) | PKHeX |
| Title defences | work 78 | PKHeX |
| Trials | flags 4120 to 4126 and 131 to 137, 157 | Names only, meaning not confirmed |
| Grand trials | flags 139 to 142 | Names only, meaning not confirmed |
| Battle Tree cleared (single, double, multi) | flags 333 to 335, super 343 to 345 | PKHeX uses 333 to 335 to unlock Super |

**ZukanData** (`0x02C00`): caught bits at `+ 0x88` (species `s` is bit `s - 1`), seen bits in
four parts of `0x8C` bytes from `+ 0xF0`. A caught count is a chain of `A:0xK…` (bit count of a
byte) ending in `M:0xK…>=N`.

**Record** (`0x6A200`): records 0 to 99 are 32 bits at `+ 4 * id`, 100 to 199 are 16 bits at
`+ 0x190 + 2 * (id - 100)`. 6 Pokémon caught, 8 eggs hatched, 9 Pokémon evolved, 72 Totem
Stickers, 100 title defences.

**Battle Tree** (`0x6B800`): 16-bit streaks at `+ 8 * type`, `+ 2` for Super, `+ 4` for the best
one. Which type is single, double or multi is not stated.

**PlayTime** (`0x41000`): hours 16 bits at `+ 0`, minutes at `+ 2`, seconds at `+ 3`.

## Sources

Save layout:

- PKHeX, block table of Ultra Sun and Ultra Moon: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Access/SaveBlockAccessor7USUM.cs>
- PKHeX, the blocks of generation 7 (`Misc7`, `MyStatus7`, `Stamp7`, `EventWork7`, `BattleTree7`): <https://github.com/kwsch/PKHeX/tree/master/PKHeX.Core/Saves/Substructures/Gen7>
- PKHeX, Pokédex: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/PokeDex/Zukan7.cs>
- PKHeX, records: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Records.cs> and <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Gen6/RecordBlock6.cs>
- PKHeX, game numbers: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Game/Enums/GameVersion.cs>
- PKHeX, play time: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Saves/Substructures/Gen6/PlayTime6.cs>
- PKHeX, how its editor uses stickers and flags 333 to 335: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.WinForms/Subforms/Save%20Editors/Gen7/SAV_ZygardeCell.cs>, <https://github.com/kwsch/PKHeX/blob/master/PKHeX.WinForms/Subforms/Save%20Editors/Gen7/SAV_Trainer7.cs>
- PKHeX, described flags and works: <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Resources/text/script/gen7/flags_usum_en.txt>, <https://github.com/kwsch/PKHeX/blob/master/PKHeX.Core/Resources/text/script/gen7/const_usum_en.txt>
- FlagsEditorEX plugin, every flag and work with the game's internal name: <https://github.com/fattard/FlagsEditorEXPlugin/blob/main/flagslist/flags_gen7usum_en.txt>

Addresses in memory:

- CTRPF-AR-CHEAT-CODES, Ultra Moon, codes labelled by version: <https://github.com/JourneyOver/CTRPF-AR-CHEAT-CODES/blob/master/Cheats/Pok%C3%A9mon%20Ultra%20Moon%20(GLO)/00040000001B5100.txt>
- Sharkive, Ultra Moon: <https://github.com/FlagBrew/Sharkive/blob/master/3ds/00040000001B5100.txt>
- PKMN-NTR, addresses for version 1.2: <https://github.com/drgoku282/PKMN-NTR/blob/master/PKMN-NTR/Helpers/LookupTable.cs>
- PKHeX-Plugins (LiveHeX), addresses for version 1.2: <https://github.com/architdate/PKHeX-Plugins/blob/master/PKHeX.Core.Injection/LiveHeXOffsets/RamOffsets.cs>

Triggers:

- Condition syntax: <https://docs.retroachievements.org/developer-docs/condition-syntax.html>
- AddAddress (pointers), AddSource, Measured, BitCount: <https://docs.retroachievements.org/developer-docs/>
- rcheevos, the parser: <https://github.com/RetroAchievements/rcheevos/blob/master/src/rcheevos/condition.c>

Azahar:

- Reading memory from a script: <https://github.com/azahar-emu/azahar/blob/master/dist/scripting/AzaharRPC.py>
- Cheat code format: <https://github.com/azahar-emu/azahar/blob/master/src/core/cheats/gateway_cheat.cpp>
- Memory regions: <https://github.com/azahar-emu/azahar/blob/master/src/core/memory.h>
