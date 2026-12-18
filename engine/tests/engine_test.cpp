// Runs the engine against a fake block of game memory. No test framework: each CHECK that
// fails is printed, and the process exits non-zero if any did.

#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "peel/achievements.h"

namespace {

using peel::achievements::Achievement;
using peel::achievements::Engine;

int failures = 0;

#define CHECK(condition)                                                                           \
    do {                                                                                           \
        if (!(condition)) {                                                                        \
            ++failures;                                                                            \
            std::cerr << __FILE__ << ":" << __LINE__ << ": CHECK failed: " #condition "\n";        \
        }                                                                                          \
    } while (false)

/// Sparse little-endian memory. Anything never written reads as zero, like unmapped memory.
struct FakeMemory {
    std::map<std::uint32_t, std::uint8_t> bytes;

    void Write8(std::uint32_t address, std::uint8_t value) {
        bytes[address] = value;
    }

    void Write32(std::uint32_t address, std::uint32_t value) {
        for (std::uint32_t i = 0; i < 4; ++i) {
            bytes[address + i] = static_cast<std::uint8_t>(value >> (8 * i));
        }
    }

    std::uint32_t Peek(std::uint32_t address, std::uint32_t num_bytes) const {
        std::uint32_t value = 0;
        for (std::uint32_t i = 0; i < num_bytes && i < 4; ++i) {
            const auto it = bytes.find(address + i);
            if (it != bytes.end()) {
                value |= static_cast<std::uint32_t>(it->second) << (8 * i);
            }
        }
        return value;
    }
};

std::string ReadFile(const std::string& path) {
    std::ifstream file(path, std::ios::binary);
    std::ostringstream text;
    text << file.rdbuf();
    return text.str();
}

const Achievement& ById(const Engine& engine, std::uint32_t id) {
    for (const Achievement& achievement : engine.achievements()) {
        if (achievement.id == id) {
            return achievement;
        }
    }
    static const Achievement missing;
    return missing;
}

void TestExampleSet(const std::string& set_text) {
    Engine engine;
    std::string error;
    CHECK(engine.LoadSet(set_text, &error));
    CHECK(error.empty());
    CHECK(engine.IsLoaded());
    CHECK(engine.title_id() == "0004000000FFFF00");
    CHECK(engine.achievements().size() == 3);
    CHECK(engine.TotalPoints() == 25);
    CHECK(engine.UnlockedPoints() == 0);

    std::vector<std::uint32_t> unlocked;
    engine.SetUnlockCallback(
        [&unlocked](const Achievement& achievement) { unlocked.push_back(achievement.id); });

    FakeMemory memory;
    const auto peek = [&memory](std::uint32_t address, std::uint32_t num_bytes) {
        return memory.Peek(address, num_bytes);
    };

    // Nothing unlocks while the game's memory is still empty.
    for (int frame = 0; frame < 3; ++frame) {
        engine.DoFrame(peek);
    }
    CHECK(unlocked.empty());

    // 1: the tutorial flag goes from 0 to 1.
    memory.Write8(0x08012340, 1);
    engine.DoFrame(peek);
    CHECK(unlocked == std::vector<std::uint32_t>{1});
    CHECK(ById(engine, 1).unlocked);
    CHECK(ById(engine, 1).unlock_time > 0);
    CHECK(engine.UnlockedPoints() == 5);

    // It does not unlock a second time.
    engine.DoFrame(peek);
    memory.Write8(0x08012340, 0);
    engine.DoFrame(peek);
    memory.Write8(0x08012340, 1);
    engine.DoFrame(peek);
    CHECK(unlocked.size() == 1);

    // 2: a measured achievement reports progress, then unlocks at its target.
    memory.Write32(0x08012344, 37);
    engine.DoFrame(peek);
    CHECK(!ById(engine, 2).unlocked);
    CHECK(ById(engine, 2).progress_value == 37);
    CHECK(ById(engine, 2).progress_target == 100);
    memory.Write32(0x08012344, 100);
    engine.DoFrame(peek);
    CHECK(ById(engine, 2).unlocked);
    CHECK(ById(engine, 2).progress_value == 100);

    // 3: the value is found through a pointer, as with heap data whose address moves.
    memory.Write32(0x08012350, 0x08020000);
    memory.Write8(0x08020010, 4);
    engine.DoFrame(peek);
    CHECK(!ById(engine, 3).unlocked);
    memory.Write8(0x08020010, 5);
    engine.DoFrame(peek);
    CHECK(ById(engine, 3).unlocked);
    CHECK((unlocked == std::vector<std::uint32_t>{1, 2, 3}));
    CHECK(engine.UnlockedPoints() == 25);
}

void TestProgressRoundTrip(const std::string& set_text) {
    FakeMemory memory;
    const auto peek = [&memory](std::uint32_t address, std::uint32_t num_bytes) {
        return memory.Peek(address, num_bytes);
    };

    std::string saved;
    {
        Engine engine;
        CHECK(engine.LoadSet(set_text));
        engine.DoFrame(peek);
        memory.Write8(0x08012340, 1);
        engine.DoFrame(peek);
        CHECK(ById(engine, 1).unlocked);
        saved = engine.SaveProgress();
    }

    // A fresh engine with the saved progress starts with 1 unlocked and never reports it again,
    // even though the game's memory goes through the same change.
    Engine engine;
    CHECK(engine.LoadSet(set_text));
    CHECK(engine.LoadProgress(saved));
    CHECK(ById(engine, 1).unlocked);
    CHECK(!ById(engine, 2).unlocked);

    int callbacks = 0;
    engine.SetUnlockCallback([&callbacks](const Achievement&) { ++callbacks; });
    memory.Write8(0x08012340, 0);
    engine.DoFrame(peek);
    memory.Write8(0x08012340, 1);
    engine.DoFrame(peek);
    CHECK(callbacks == 0);

    // Saving again keeps the original unlock.
    Engine reloaded;
    CHECK(reloaded.LoadSet(set_text));
    CHECK(reloaded.LoadProgress(engine.SaveProgress()));
    CHECK(ById(reloaded, 1).unlocked);
    CHECK(ById(reloaded, 1).unlock_time == ById(engine, 1).unlock_time);
}

void TestProgressRejected(const std::string& set_text) {
    Engine engine;
    std::string error;

    CHECK(!engine.LoadProgress(R"({"format":1,"title_id":"0004000000FFFF00","unlocked":{}})",
                               &error));
    CHECK(!error.empty()); // No set loaded yet

    CHECK(engine.LoadSet(set_text));
    CHECK(!engine.LoadProgress("not json"));
    CHECK(!engine.LoadProgress(R"({"format":1,"title_id":"0004000000AAAA00","unlocked":{"1":5}})"));
    CHECK(!engine.LoadProgress(R"({"format":2,"title_id":"0004000000FFFF00","unlocked":{"1":5}})"));
    // One bad entry rejects the whole file and leaves everything locked.
    CHECK(!engine.LoadProgress(
        R"({"format":1,"title_id":"0004000000FFFF00","unlocked":{"1":5,"x":6}})"));
    CHECK(!ById(engine, 1).unlocked);

    // Unlocks of achievements that are not in the set survive a save.
    CHECK(engine.LoadProgress(
        R"({"format":1,"title_id":"0004000000FFFF00","unlocked":{"2":7,"999":8}})"));
    CHECK(ById(engine, 2).unlocked);
    CHECK(engine.SaveProgress().find("\"999\"") != std::string::npos);
}

void TestReset(const std::string& set_text) {
    Engine engine;
    CHECK(engine.LoadSet(set_text));

    FakeMemory memory;
    const auto peek = [&memory](std::uint32_t address, std::uint32_t num_bytes) {
        return memory.Peek(address, num_bytes);
    };

    // A savestate is loaded in which the tutorial flag is already 1. The engine must not treat
    // that jump as the game setting the flag.
    engine.DoFrame(peek);
    memory.Write8(0x08012340, 1);
    engine.Reset();
    for (int frame = 0; frame < 3; ++frame) {
        engine.DoFrame(peek);
    }
    CHECK(!ById(engine, 1).unlocked);
}

void TestInvalidSets() {
    using peel::achievements::ValidateSet;

    Engine engine;
    std::string error;
    CHECK(!engine.LoadSet("{", &error));
    CHECK(!error.empty());
    CHECK(!engine.IsLoaded());

    CHECK(!ValidateSet("[]").empty());
    CHECK(!ValidateSet(R"({"format":2})").empty());
    CHECK(!ValidateSet(
               R"({"format":1,"title_id":"0004000000FFFF00","title":"T","achievements":[]})")
               .empty());

    const std::string head = R"({"format":1,"title_id":"0004000000FFFF00","title":"T",)";
    // A trigger rcheevos can not parse
    CHECK(!ValidateSet(head + R"("achievements":[{"id":1,"title":"A","description":"D",)"
                              R"("points":5,"trigger":"this is not a trigger"}]})")
               .empty());
    // Duplicate ids
    CHECK(!ValidateSet(head + R"("achievements":[)"
                              R"({"id":1,"title":"A","description":"D","points":5,)"
                              R"("trigger":"0xH08012340=1"},)"
                              R"({"id":1,"title":"B","description":"D","points":5,)"
                              R"("trigger":"0xH08012340=2"}]})")
               .empty());
    // Lower-case title id
    CHECK(!ValidateSet(R"({"format":1,"title_id":"0004000000ffff00","title":"T",)"
                       R"("achievements":[{"id":1,"title":"A","description":"D","points":5,)"
                       R"("trigger":"0xH08012340=1"}]})")
               .empty());
    // And one that is fine
    CHECK(ValidateSet(head + R"("achievements":[{"id":1,"title":"A","description":"D",)"
                             R"("points":5,"trigger":"0xH08012340=1"}]})")
              .empty());

    // A failed load leaves the previously loaded set in place.
    CHECK(engine.LoadSet(head + R"("achievements":[{"id":1,"title":"A","description":"D",)"
                                R"("points":5,"trigger":"0xH08012340=1"}]})"));
    CHECK(!engine.LoadSet("{"));
    CHECK(engine.IsLoaded());
    CHECK(engine.achievements().size() == 1);
}

} // Anonymous namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: engine_test <path to examples/0004000000FFFF00.json>\n";
        return 2;
    }
    const std::string set_text = ReadFile(argv[1]);
    if (set_text.empty()) {
        std::cerr << "cannot read " << argv[1] << "\n";
        return 2;
    }

    TestExampleSet(set_text);
    TestProgressRoundTrip(set_text);
    TestProgressRejected(set_text);
    TestReset(set_text);
    TestInvalidSets();

    if (failures != 0) {
        std::cerr << failures << " check(s) failed\n";
        return 1;
    }
    std::cout << "all checks passed\n";
    return 0;
}
