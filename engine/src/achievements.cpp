#include "peel/achievements.h"

#include <algorithm>
#include <ctime>
#include <map>
#include <unordered_map>
#include <unordered_set>
#include <utility>

#include <nlohmann/json.hpp>
#include <rc_error.h>
#include <rc_runtime.h>
#include <rc_runtime_types.h>

#include "trigger_check.h"

namespace peel::achievements {

namespace {

using Json = nlohmann::json;

constexpr std::uint32_t kMaxPoints = 100;

struct SetData {
    std::string title_id;
    std::string title;
    std::vector<Achievement> achievements;
    std::vector<std::string> triggers; // Parallel to `achievements`
};

bool IsTitleId(const std::string& text) {
    if (text.size() != 16) {
        return false;
    }
    for (const char c : text) {
        if (!((c >= '0' && c <= '9') || (c >= 'A' && c <= 'F'))) {
            return false;
        }
    }
    return true;
}

bool IsText(const Json& object, const char* key) {
    const auto it = object.find(key);
    return it != object.end() && it->is_string() && !it->get_ref<const std::string&>().empty();
}

/// Reads a set into `out`, appending one message to `problems` for each thing wrong with it.
/// `out` is only meaningful if no problems were added.
void ParseSet(std::string_view json_text, SetData& out, std::vector<std::string>& problems) {
    const Json root = Json::parse(json_text, nullptr, /*allow_exceptions=*/false);
    if (root.is_discarded() || !root.is_object()) {
        problems.emplace_back("not a JSON object");
        return;
    }

    const auto format = root.find("format");
    if (format == root.end() || !format->is_number_integer() ||
        format->get<std::int64_t>() != kFormatVersion) {
        // A newer format may mean anything, so do not try to read the rest.
        problems.emplace_back("\"format\" must be " + std::to_string(kFormatVersion));
        return;
    }

    if (IsText(root, "title_id") && IsTitleId(root["title_id"].get<std::string>())) {
        out.title_id = root["title_id"].get<std::string>();
    } else {
        problems.emplace_back("\"title_id\" must be 16 upper-case hexadecimal digits");
    }

    if (IsText(root, "title")) {
        out.title = root["title"].get<std::string>();
    } else {
        problems.emplace_back("\"title\" must be a non-empty string");
    }

    const auto list = root.find("achievements");
    if (list == root.end() || !list->is_array() || list->empty()) {
        problems.emplace_back("\"achievements\" must be a non-empty list");
        return;
    }

    std::unordered_set<std::uint32_t> seen_ids;
    std::size_t number = 0;
    for (const Json& entry : *list) {
        const std::string where = "achievement #" + std::to_string(++number) + ": ";
        if (!entry.is_object()) {
            problems.emplace_back(where + "must be an object");
            continue;
        }

        Achievement achievement;

        const auto id = entry.find("id");
        if (id == entry.end() || !id->is_number_integer() || id->get<std::int64_t>() < 1 ||
            id->get<std::int64_t>() > 0x7FFFFFFF) {
            problems.emplace_back(where + "\"id\" must be a whole number of 1 or more");
        } else {
            achievement.id = id->get<std::uint32_t>();
            if (!seen_ids.insert(achievement.id).second) {
                problems.emplace_back(where + "\"id\" " + std::to_string(achievement.id) +
                                      " is used more than once");
            }
        }

        if (IsText(entry, "title")) {
            achievement.title = entry["title"].get<std::string>();
        } else {
            problems.emplace_back(where + "\"title\" must be a non-empty string");
        }

        if (IsText(entry, "description")) {
            achievement.description = entry["description"].get<std::string>();
        } else {
            problems.emplace_back(where + "\"description\" must be a non-empty string");
        }

        const auto points = entry.find("points");
        if (points == entry.end() || !points->is_number_integer() ||
            points->get<std::int64_t>() < 0 || points->get<std::int64_t>() > kMaxPoints) {
            problems.emplace_back(where + "\"points\" must be between 0 and " +
                                  std::to_string(kMaxPoints));
        } else {
            achievement.points = points->get<std::uint32_t>();
        }

        std::string trigger;
        if (IsText(entry, "trigger")) {
            trigger = entry["trigger"].get<std::string>();
            int parsed = 0;
            const int size = peel_ach_trigger_check(trigger.c_str(), &parsed);
            if (size < 0) {
                problems.emplace_back(where + "\"trigger\" is not valid: " + rc_error_str(size));
            } else if (static_cast<std::size_t>(parsed) != trigger.size()) {
                // rcheevos would silently drop the rest and unlock on the first part alone.
                problems.emplace_back(where + "\"trigger\" can not be read past character " +
                                      std::to_string(parsed + 1));
            }
        } else {
            problems.emplace_back(where + "\"trigger\" must be a non-empty string");
        }

        out.achievements.push_back(std::move(achievement));
        out.triggers.push_back(std::move(trigger));
    }
}

std::string JoinProblems(const std::vector<std::string>& problems) {
    std::string text;
    for (const std::string& problem : problems) {
        if (!text.empty()) {
            text += "; ";
        }
        text += problem;
    }
    return text;
}

void SetError(std::string* error, std::string message) {
    if (error) {
        *error = std::move(message);
    }
}

} // Anonymous namespace

struct Engine::Impl {
    rc_runtime_t runtime{};
    bool runtime_ready = false;

    std::string title_id;
    std::string title;
    std::vector<Achievement> achievements;
    std::vector<std::string> triggers;
    std::unordered_map<std::uint32_t, std::size_t> index_by_id;

    /// Unlock times of achievements that are not in the loaded set, kept so that removing an
    /// achievement from a set and adding it back does not cost the player their unlock.
    std::map<std::uint32_t, std::int64_t> other_unlocks;

    UnlockFn unlock_callback;

    // Only set while DoFrame() runs
    const PeekFn* frame_peek = nullptr;
    std::vector<std::uint32_t> frame_triggered;

    // rc_runtime's event handler takes no user pointer, so the engine being evaluated is
    // published here for the duration of DoFrame().
    static thread_local Impl* evaluating;

    ~Impl() {
        DestroyRuntime();
    }

    void DestroyRuntime() {
        if (runtime_ready) {
            rc_runtime_destroy(&runtime);
            runtime_ready = false;
        }
    }

    void Clear() {
        DestroyRuntime();
        title_id.clear();
        title.clear();
        achievements.clear();
        triggers.clear();
        index_by_id.clear();
        other_unlocks.clear();
    }

    void MarkUnlocked(Achievement& achievement, std::int64_t when) {
        achievement.unlocked = true;
        achievement.unlock_time = when;
        if (achievement.progress_target != 0) {
            achievement.progress_value = achievement.progress_target;
        }
        rc_runtime_deactivate_achievement(&runtime, achievement.id);
    }

    static std::uint32_t RC_CCONV Peek(std::uint32_t address, std::uint32_t num_bytes, void* ud) {
        const Impl* impl = static_cast<const Impl*>(ud);
        return (*impl->frame_peek)(address, num_bytes);
    }

    static void RC_CCONV OnEvent(const rc_runtime_event_t* event) {
        if (evaluating && event->type == RC_RUNTIME_EVENT_ACHIEVEMENT_TRIGGERED) {
            evaluating->frame_triggered.push_back(event->id);
        }
    }
};

thread_local Engine::Impl* Engine::Impl::evaluating = nullptr;

Engine::Engine() : impl_{std::make_unique<Impl>()} {}

Engine::~Engine() = default;

bool Engine::LoadSet(std::string_view json_text, std::string* error) {
    SetData data;
    std::vector<std::string> problems;
    ParseSet(json_text, data, problems);
    if (!problems.empty()) {
        SetError(error, JoinProblems(problems));
        return false;
    }

    Impl& impl = *impl_;
    impl.Clear();
    rc_runtime_init(&impl.runtime);
    impl.runtime_ready = true;

    for (std::size_t i = 0; i < data.achievements.size(); ++i) {
        const int result = rc_runtime_activate_achievement(
            &impl.runtime, data.achievements[i].id, data.triggers[i].c_str(), nullptr, 0);
        if (result != RC_OK) {
            // ParseSet already checked every trigger, so this is not expected to happen.
            impl.Clear();
            SetError(error, "achievement " + std::to_string(data.achievements[i].id) + ": " +
                                rc_error_str(result));
            return false;
        }
        impl.index_by_id.emplace(data.achievements[i].id, i);
    }

    impl.title_id = std::move(data.title_id);
    impl.title = std::move(data.title);
    impl.achievements = std::move(data.achievements);
    impl.triggers = std::move(data.triggers);
    return true;
}

void Engine::Unload() {
    impl_->Clear();
}

bool Engine::IsLoaded() const {
    return impl_->runtime_ready;
}

const std::string& Engine::title_id() const {
    return impl_->title_id;
}

const std::string& Engine::title() const {
    return impl_->title;
}

bool Engine::LoadProgress(std::string_view json_text, std::string* error) {
    Impl& impl = *impl_;
    if (!impl.runtime_ready) {
        SetError(error, "no set is loaded");
        return false;
    }

    const Json root = Json::parse(json_text, nullptr, /*allow_exceptions=*/false);
    if (root.is_discarded() || !root.is_object()) {
        SetError(error, "not a JSON object");
        return false;
    }
    const auto format = root.find("format");
    if (format == root.end() || !format->is_number_integer() ||
        format->get<std::int64_t>() != kFormatVersion) {
        SetError(error, "\"format\" must be " + std::to_string(kFormatVersion));
        return false;
    }
    const auto title_id = root.find("title_id");
    if (title_id == root.end() || !title_id->is_string() ||
        title_id->get<std::string>() != impl.title_id) {
        SetError(error, "this progress belongs to another title");
        return false;
    }
    const auto unlocked = root.find("unlocked");
    if (unlocked == root.end() || !unlocked->is_object()) {
        SetError(error, "\"unlocked\" must be an object");
        return false;
    }

    // Read everything before changing anything, so a damaged file changes nothing.
    std::map<std::uint32_t, std::int64_t> entries;
    for (const auto& [key, value] : unlocked->items()) {
        std::size_t parsed = 0;
        unsigned long id = 0;
        try {
            id = std::stoul(key, &parsed);
        } catch (const std::exception&) {
            parsed = 0;
        }
        if (parsed != key.size() || id < 1 || id > 0x7FFFFFFF || !value.is_number_integer()) {
            SetError(error, "\"unlocked\" has an entry that is not an id and a time");
            return false;
        }
        entries.emplace(static_cast<std::uint32_t>(id), value.get<std::int64_t>());
    }

    for (const auto& [id, when] : entries) {
        const auto it = impl.index_by_id.find(id);
        if (it == impl.index_by_id.end()) {
            impl.other_unlocks[id] = when;
        } else if (!impl.achievements[it->second].unlocked) {
            impl.MarkUnlocked(impl.achievements[it->second], when);
        }
    }
    return true;
}

std::string Engine::SaveProgress() const {
    const Impl& impl = *impl_;

    Json unlocked = Json::object();
    for (const auto& [id, when] : impl.other_unlocks) {
        unlocked[std::to_string(id)] = when;
    }
    for (const Achievement& achievement : impl.achievements) {
        if (achievement.unlocked) {
            unlocked[std::to_string(achievement.id)] = achievement.unlock_time;
        }
    }

    Json root = Json::object();
    root["format"] = kFormatVersion;
    root["title_id"] = impl.title_id;
    root["unlocked"] = std::move(unlocked);
    return root.dump(2);
}

void Engine::SetUnlockCallback(UnlockFn callback) {
    impl_->unlock_callback = std::move(callback);
}

void Engine::DoFrame(const PeekFn& peek) {
    Impl& impl = *impl_;
    if (!impl.runtime_ready || !peek) {
        return;
    }

    impl.frame_peek = &peek;
    impl.frame_triggered.clear();
    Impl::evaluating = &impl;
    rc_runtime_do_frame(&impl.runtime, Impl::OnEvent, Impl::Peek, &impl, nullptr);
    Impl::evaluating = nullptr;
    impl.frame_peek = nullptr;

    for (Achievement& achievement : impl.achievements) {
        if (achievement.unlocked) {
            continue;
        }
        unsigned value = 0;
        unsigned target = 0;
        if (rc_runtime_get_achievement_measured(&impl.runtime, achievement.id, &value, &target) &&
            target != 0) {
            achievement.progress_value = value < target ? value : target;
            achievement.progress_target = target;
        }
    }

    // The callback runs after evaluation is over, so it is free to call back into the engine.
    std::vector<std::uint32_t> triggered = std::move(impl.frame_triggered);
    impl.frame_triggered.clear();
    // rc_runtime reports in an order of its own. Announce in the order of the set.
    const auto position = [&impl](std::uint32_t id) {
        const auto it = impl.index_by_id.find(id);
        return it == impl.index_by_id.end() ? impl.achievements.size() : it->second;
    };
    std::stable_sort(triggered.begin(), triggered.end(),
                     [&position](std::uint32_t left, std::uint32_t right) {
                         return position(left) < position(right);
                     });
    const auto now = static_cast<std::int64_t>(std::time(nullptr));
    for (const std::uint32_t id : triggered) {
        const auto it = impl.index_by_id.find(id);
        if (it == impl.index_by_id.end() || impl.achievements[it->second].unlocked) {
            continue;
        }
        impl.MarkUnlocked(impl.achievements[it->second], now);
        if (impl.unlock_callback) {
            // Copied because the callback may unload or reload the set.
            const Achievement achievement = impl.achievements[it->second];
            impl.unlock_callback(achievement);
            if (!impl.runtime_ready) {
                return;
            }
        }
    }
}

void Engine::Reset() {
    if (impl_->runtime_ready) {
        rc_runtime_reset(&impl_->runtime);
    }
}

const std::vector<Achievement>& Engine::achievements() const {
    return impl_->achievements;
}

std::uint32_t Engine::TotalPoints() const {
    std::uint32_t total = 0;
    for (const Achievement& achievement : impl_->achievements) {
        total += achievement.points;
    }
    return total;
}

std::uint32_t Engine::UnlockedPoints() const {
    std::uint32_t total = 0;
    for (const Achievement& achievement : impl_->achievements) {
        if (achievement.unlocked) {
            total += achievement.points;
        }
    }
    return total;
}

std::vector<std::string> ValidateSet(std::string_view json_text) {
    SetData data;
    std::vector<std::string> problems;
    ParseSet(json_text, data, problems);
    return problems;
}

} // namespace peel::achievements
