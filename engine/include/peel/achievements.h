// Peel 3DS achievement engine.
//
// Evaluates the achievement set of one title against the memory of the running game. The
// engine only ever reads memory, through a callback supplied by the emulator, so a set can
// not change how a game behaves.

#pragma once

#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace peel::achievements {

/// Version of the set file format this engine reads. See docs/format.md.
inline constexpr int kFormatVersion = 1;

struct Achievement {
    std::uint32_t id = 0;
    std::string title;
    std::string description;
    std::uint32_t points = 0;

    bool unlocked = false;
    /// Seconds since the Unix epoch at which it was unlocked, or 0.
    std::int64_t unlock_time = 0;

    /// Progress of a measured achievement, e.g. 37 of 100. Both are 0 if it is not measured.
    std::uint32_t progress_value = 0;
    std::uint32_t progress_target = 0;
};

/// Reads `num_bytes` (1 to 4) of game memory at `address` as a little-endian number.
/// `address` is a virtual address of the application process. Unmapped memory must read as 0.
using PeekFn = std::function<std::uint32_t(std::uint32_t address, std::uint32_t num_bytes)>;

using UnlockFn = std::function<void(const Achievement&)>;

class Engine {
public:
    Engine();
    ~Engine();
    Engine(const Engine&) = delete;
    Engine& operator=(const Engine&) = delete;

    /// Loads a set, replacing any set already loaded. On failure nothing is loaded and
    /// `error` (if given) says why.
    bool LoadSet(std::string_view json_text, std::string* error = nullptr);
    void Unload();
    [[nodiscard]] bool IsLoaded() const;

    [[nodiscard]] const std::string& title_id() const;
    [[nodiscard]] const std::string& title() const;

    /// Restores what the player already unlocked, from text made by SaveProgress(). Call it
    /// after LoadSet(). Progress saved for another title is rejected. Unlocks of achievements
    /// that are no longer in the set are kept and written back by SaveProgress().
    bool LoadProgress(std::string_view json_text, std::string* error = nullptr);
    [[nodiscard]] std::string SaveProgress() const;

    /// Called from DoFrame() once for each achievement as it unlocks.
    void SetUnlockCallback(UnlockFn callback);

    /// Evaluates every locked achievement. Call once per emulated frame, on the thread that
    /// may read game memory.
    void DoFrame(const PeekFn& peek);

    /// Forgets everything measured so far (hit counts, previous values) without touching
    /// unlocks. Call after a savestate is loaded or the game is reset.
    void Reset();

    [[nodiscard]] const std::vector<Achievement>& achievements() const;
    [[nodiscard]] std::uint32_t TotalPoints() const;
    [[nodiscard]] std::uint32_t UnlockedPoints() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

/// Checks a set without running it. Returns one message per problem; empty means it is valid.
[[nodiscard]] std::vector<std::string> ValidateSet(std::string_view json_text);

} // namespace peel::achievements
