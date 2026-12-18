<p align="center"><strong>English</strong> · <a href="README.ko.md">한국어</a></p>

# Peel 3DS Achievements

Achievement sets for [Peel 3DS](https://github.com/ievy3/Peel-3DS), and the engine that
evaluates them.

RetroAchievements does not support the Nintendo 3DS, so this project provides achievements
that work entirely on the device: no account, no server. Triggers use the same syntax as
RetroAchievements (through its [rcheevos](https://github.com/RetroAchievements/rcheevos)
library), which keeps the door open to moving sets over if 3DS support arrives there.

**Status: early work.** The engine builds and passes its tests. Peel 3DS uses it on its
`achievements` branch (a notice on unlock and an Achievements tab in the pause menu), which is
not in a release yet, and there are no sets for real games. The sets are listed at
<https://ievy3.github.io/Peel-3DS-Achievements/>.

## Getting a set onto the device

Download the set from the site and copy it into `/data/peel/achievements/sets` on the device
(make the folder if it is missing). The development build of Peel 3DS can also fetch the set
of one game when you ask for it, from the game's tools in the library; this is not in a
released Peel 3DS. It reads the list of sets and the set file from the site and sends nothing
about you or the device. Progress stays on the device either way.

## What is here

| Path | Contents |
| --- | --- |
| `sets/` | One achievement set per title |
| `drafts/` | Sets that have not been tried in the game yet |
| `examples/` | A made-up set used by the tests and as a template |
| `engine/` | C++17 library that loads a set and checks it against game memory each frame |
| `tools/validate.py` | Checks the structure of set files |
| `tools/build_site.py` | Builds the site and its `index.json`, the list of sets the app reads |
| `docs/format.md` | The set file format |
| `docs/authoring.md` | How to make a set (draft) |

## Building the engine

Requires CMake 3.16 or later and a C++17 compiler. rcheevos and nlohmann/json are downloaded
during configuration.

```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

## Using the engine

```cpp
#include "peel/achievements.h"

peel::achievements::Engine engine;
engine.LoadSet(set_json);
engine.LoadProgress(saved_json);   // if the player has played before
engine.SetUnlockCallback([](const peel::achievements::Achievement& a) { /* show a toast */ });

// Once per emulated frame, on the emulation thread:
engine.DoFrame([&](std::uint32_t address, std::uint32_t num_bytes) {
    return ReadGameMemory(address, num_bytes);   // little-endian, 0 if unmapped
});

// After loading a savestate or resetting the game:
engine.Reset();

// Whenever something unlocked, and on exit:
WriteFile(engine.SaveProgress());
```

The engine never writes to game memory.

## Not here yet

- A released Peel 3DS with achievements: the hook, the screens and fetching a set from the
  library are in the development build only
- Leaderboards, accounts or any online comparison

## License

[MIT](LICENSE). It covers the engine, the tools, the sets and the pictures of the site in this
repository. rcheevos (MIT) and nlohmann/json (MIT) are downloaded when the engine is built and
keep their own licenses.
