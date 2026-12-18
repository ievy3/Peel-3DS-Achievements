#include "peel/achievements_c.h"

#include <cstdio>
#include <cstring>
#include <deque>
#include <fstream>
#include <memory>
#include <sstream>
#include <string>

#include "peel/achievements.h"

#ifndef _WIN32
#include <fcntl.h>
#include <unistd.h>
#endif

namespace {

using peel::achievements::Achievement;
using peel::achievements::Engine;

struct Session {
    Engine engine;
    std::string progress_path;
    peel_ach_read_fn read = nullptr;
    std::deque<Achievement> pending;
    bool progress_dirty = false;
};

std::unique_ptr<Session> session;
std::string last_error;

bool ReadFile(const std::string& path, std::string& out) {
    std::ifstream file(path, std::ios::binary);
    if (!file) {
        return false;
    }
    std::ostringstream text;
    text << file.rdbuf();
    out = text.str();
    return !file.bad();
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

void SaveProgress(Session& current) {
    if (current.progress_dirty && WriteFileAtomic(current.progress_path,
                                                  current.engine.SaveProgress())) {
        current.progress_dirty = false;
    }
    // On failure it stays dirty and is tried again after the next frame that unlocks
    // something, and when the session closes.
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
        if (!ReadFile(set_path, set_text)) {
            return PEEL_ACH_NO_SET;
        }

        auto opened = std::make_unique<Session>();
        if (!opened->engine.LoadSet(set_text, &last_error)) {
            return PEEL_ACH_BAD_SET;
        }
        opened->progress_path = progress_path;
        opened->read = read;

        std::string progress_text;
        if (ReadFile(opened->progress_path, progress_text) &&
            !opened->engine.LoadProgress(progress_text)) {
            // Keep the unreadable file out of the way instead of overwriting it.
            const std::string damaged = opened->progress_path + ".damaged";
            std::remove(damaged.c_str());
            std::rename(opened->progress_path.c_str(), damaged.c_str());
        }

        Session* raw = opened.get();
        opened->engine.SetUnlockCallback([raw](const Achievement& achievement) {
            raw->pending.push_back(achievement);
            raw->progress_dirty = true;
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
        SaveProgress(*session);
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
        const Achievement achievement = std::move(session->pending.front());
        session->pending.pop_front();

        std::uint32_t unlocked = 0;
        for (const Achievement& other : session->engine.achievements()) {
            unlocked += other.unlocked ? 1 : 0;
        }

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
        SaveProgress(*session);
    } catch (...) {
    }
    session.reset();
}

const char* peel_ach_last_error(void) {
    return last_error.c_str();
}

} // extern "C"
