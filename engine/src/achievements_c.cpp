#include "peel/achievements_c.h"

#include <cerrno>
#include <cstdio>
#include <cstring>
#include <deque>
#include <memory>
#include <string>

#include "peel/achievements.h"

#ifndef _WIN32
#include <fcntl.h>
#include <unistd.h>
#endif

namespace {

using peel::achievements::Achievement;
using peel::achievements::Engine;

struct Unlock {
    Achievement achievement;
    std::uint32_t unlocked_count; // of the title, when this one unlocked
};

/// Frames to wait before a progress file that could not be written is tried again.
constexpr int kSaveRetryFrames = 600;

struct Session {
    Engine engine;
    std::string progress_path;
    peel_ach_read_fn read = nullptr;
    std::deque<Unlock> pending;
    bool progress_dirty = false;
    int save_wait = 0;
    /// The progress file is there but could not be read. Writing would replace it.
    bool keep_progress_file = false;
    /// The game's memory could not be read on the last frame.
    bool memory_lost = false;
};

std::unique_ptr<Session> session;
std::string last_error;

enum class Read { Ok, Missing, Failed };

Read ReadFile(const std::string& path, std::string& out) {
    errno = 0;
    std::FILE* file = std::fopen(path.c_str(), "rb");
    if (!file) {
        return errno == ENOENT ? Read::Missing : Read::Failed;
    }
    out.clear();
    char buffer[4096];
    std::size_t count;
    while ((count = std::fread(buffer, 1, sizeof(buffer), file)) > 0) {
        out.append(buffer, count);
    }
    const bool failed = std::ferror(file) != 0;
    std::fclose(file);
    return failed ? Read::Failed : Read::Ok;
}

/// Replaces `path` with `text` so that a power cut leaves either the old file or the new one.
bool WriteFileAtomic(const std::string& path, const std::string& text) {
    const std::string temporary = path + ".tmp";
    std::FILE* file = std::fopen(temporary.c_str(), "wb");
    if (!file) {
        return false;
    }
    bool ok = std::fwrite(text.data(), 1, text.size(), file) == text.size();
    ok = std::fflush(file) == 0 && ok;
#ifndef _WIN32
    ok = fsync(fileno(file)) == 0 && ok;
#endif
    ok = std::fclose(file) == 0 && ok;
    if (!ok) {
        std::remove(temporary.c_str());
        return false;
    }
#ifdef _WIN32
    std::remove(path.c_str()); // rename() does not replace an existing file on Windows
#endif
    if (std::rename(temporary.c_str(), path.c_str()) != 0) {
        std::remove(temporary.c_str());
        return false;
    }
#ifndef _WIN32
    // The new name is only safe from a power cut once the directory is written too. Some
    // filesystems refuse this; the file itself is already complete then.
    const std::size_t slash = path.find_last_of('/');
    const std::string directory = slash == std::string::npos ? "." : path.substr(0, slash + 1);
    const int fd = open(directory.c_str(), O_RDONLY | O_DIRECTORY);
    if (fd >= 0) {
        fsync(fd);
        close(fd);
    }
#endif
    return true;
}

/// Copies as much of `text` as fits, without cutting a UTF-8 character in half.
void CopyText(char* out, std::size_t capacity, const std::string& text) {
    std::size_t length = text.size() < capacity ? text.size() : capacity - 1;
    while (length > 0 && length < text.size() &&
           (static_cast<unsigned char>(text[length]) & 0xC0) == 0x80) {
        --length;
    }
    std::memcpy(out, text.data(), length);
    out[length] = '\0';
}

/// Writes the progress file if it is out of date. After a failure it stays out of date and is
/// tried again on the next unlock, every kSaveRetryFrames frames, and when the session closes:
/// not on every frame, which would keep a full card busy for the rest of the game.
void SaveProgress(Session& current, bool now) {
    if (!current.progress_dirty || current.keep_progress_file) {
        return;
    }
    if (!now && current.save_wait > 0) {
        --current.save_wait;
        return;
    }
    if (WriteFileAtomic(current.progress_path, current.engine.SaveProgress())) {
        current.progress_dirty = false;
        current.save_wait = 0;
    } else {
        current.save_wait = kSaveRetryFrames;
    }
}

} // Anonymous namespace

extern "C" {

int peel_ach_open(const char* set_path, const char* progress_path, peel_ach_read_fn read) {
    try {
        peel_ach_close();
        last_error.clear();
        if (!set_path || !progress_path || !read) {
            last_error = "missing argument";
            return PEEL_ACH_BAD_ARGUMENT;
        }

        std::string set_text;
        const Read set_read = ReadFile(set_path, set_text);
        if (set_read == Read::Missing) {
            return PEEL_ACH_NO_SET;
        }
        if (set_read == Read::Failed) {
            last_error = "the set file can not be read";
            return PEEL_ACH_BAD_SET;
        }

        auto opened = std::make_unique<Session>();
        if (!opened->engine.LoadSet(set_text, &last_error)) {
            return PEEL_ACH_BAD_SET;
        }
        opened->progress_path = progress_path;
        opened->read = read;

        std::string progress_text;
        const Read progress_read = ReadFile(opened->progress_path, progress_text);
        if (progress_read == Read::Failed) {
            // It may be whole and only out of reach right now. Play on, but leave it alone.
            opened->keep_progress_file = true;
        } else if (progress_read == Read::Ok && !opened->engine.LoadProgress(progress_text)) {
            // Keep the damaged file out of the way instead of overwriting it.
            const std::string damaged = opened->progress_path + ".damaged";
            std::remove(damaged.c_str());
            std::rename(opened->progress_path.c_str(), damaged.c_str());
        }

        Session* raw = opened.get();
        opened->engine.SetUnlockCallback([raw](const Achievement& achievement) {
            std::uint32_t unlocked = 0;
            for (const Achievement& other : raw->engine.achievements()) {
                unlocked += other.unlocked ? 1 : 0;
            }
            raw->pending.push_back({achievement, unlocked});
            raw->progress_dirty = true;
            raw->save_wait = 0;
        });

        session = std::move(opened);
        return PEEL_ACH_OK;
    } catch (...) {
        session.reset();
        last_error = "internal error";
        return PEEL_ACH_BAD_SET;
    }
}

void peel_ach_frame(void) {
    if (!session) {
        return;
    }
    try {
        const peel_ach_read_fn read = session->read;
        // While the game's memory can not be read (no process yet, or the title is being
        // restarted) there is nothing to judge. Reading zeros instead would look like every
        // counter dropping to 0 at once, which is what many triggers wait for.
        unsigned char probe = 0;
        if (read(0, &probe, 1) != 0) {
            session->memory_lost = true;
            SaveProgress(*session, false);
            return;
        }
        if (session->memory_lost) {
            session->memory_lost = false;
            session->engine.Reset();
        }
        session->engine.DoFrame([read](std::uint32_t address, std::uint32_t num_bytes) {
            unsigned char bytes[4] = {0, 0, 0, 0};
            if (num_bytes > 4 || read(address, bytes, num_bytes) != 0) {
                return std::uint32_t{0};
            }
            return static_cast<std::uint32_t>(bytes[0]) |
                   static_cast<std::uint32_t>(bytes[1]) << 8 |
                   static_cast<std::uint32_t>(bytes[2]) << 16 |
                   static_cast<std::uint32_t>(bytes[3]) << 24;
        });
        SaveProgress(*session, false);
    } catch (...) {
        // A frame that could not be evaluated is skipped. The game goes on.
    }
}

int peel_ach_next_unlock(struct peel_ach_unlock* out) {
    if (!session || !out || out->size < sizeof(struct peel_ach_unlock) ||
        session->pending.empty()) {
        return 0;
    }
    try {
        const Unlock unlock = std::move(session->pending.front());
        session->pending.pop_front();
        const Achievement& achievement = unlock.achievement;
        const std::uint32_t unlocked = unlock.unlocked_count;

        const std::uint32_t size = out->size;
        std::memset(out, 0, sizeof(*out));
        out->size = size;
        out->id = achievement.id;
        out->points = achievement.points;
        out->unlocked_count = unlocked;
        out->total_count = static_cast<std::uint32_t>(session->engine.achievements().size());
        CopyText(out->title, sizeof(out->title), achievement.title);
        CopyText(out->description, sizeof(out->description), achievement.description);
        return 1;
    } catch (...) {
        return 0;
    }
}

uint32_t peel_ach_count(void) {
    return session ? static_cast<std::uint32_t>(session->engine.achievements().size()) : 0;
}

int peel_ach_item(uint32_t index, struct peel_ach_item* out) {
    if (!session || !out || out->size < sizeof(struct peel_ach_item) ||
        index >= session->engine.achievements().size()) {
        return 0;
    }
    try {
        const Achievement& achievement = session->engine.achievements()[index];
        const std::uint32_t size = out->size;
        std::memset(out, 0, sizeof(*out));
        out->size = size;
        out->id = achievement.id;
        out->points = achievement.points;
        out->unlocked = achievement.unlocked ? 1 : 0;
        out->unlock_time = achievement.unlocked ? achievement.unlock_time : 0;
        out->progress_value = achievement.progress_value;
        out->progress_target = achievement.progress_target;
        CopyText(out->title, sizeof(out->title), achievement.title);
        CopyText(out->description, sizeof(out->description), achievement.description);
        return 1;
    } catch (...) {
        return 0;
    }
}

void peel_ach_reset(void) {
    if (session) {
        session->engine.Reset();
    }
}

void peel_ach_close(void) {
    if (!session) {
        return;
    }
    try {
        SaveProgress(*session, true);
    } catch (...) {
    }
    session.reset();
}

const char* peel_ach_last_error(void) {
    return last_error.c_str();
}

} // extern "C"
