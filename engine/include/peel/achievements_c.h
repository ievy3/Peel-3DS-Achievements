/* C interface of the Peel 3DS achievement engine, for a frontend that runs one game at a time.
 *
 * Every function is to be called on the thread that runs the emulator, between frames. None of
 * them throws. Typical use:
 *
 *     peel_ach_open("sets/0004000000030800.json", "save/0004000000030800.json", read_memory);
 *     for each frame {
 *         run the emulator for one frame;
 *         peel_ach_frame();
 *         struct peel_ach_unlock unlock = { sizeof unlock };
 *         while (peel_ach_next_unlock(&unlock)) show a notice;
 *     }
 *     peel_ach_close();
 */

#ifndef PEEL_ACHIEVEMENTS_C_H
#define PEEL_ACHIEVEMENTS_C_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum peel_ach_status {
    PEEL_ACH_OK = 0,
    PEEL_ACH_NO_SET = 1,       /* there is no set file: this title has no achievements */
    PEEL_ACH_BAD_SET = 2,      /* the set file is there but can not be used */
    PEEL_ACH_BAD_ARGUMENT = 3
};

/* Copies `size` bytes of game memory at `address`, a virtual address of the application
 * process, to `out`. Unmapped bytes are to be written as 0. Returns 0 if `out` was filled. */
typedef int (*peel_ach_read_fn)(uint32_t address, void* out, uint32_t size);

/* Starts with its size, set by the caller to sizeof(its own struct), so that fields can be
 * added at the end later. Text is UTF-8, cut at a character boundary if it does not fit. */
struct peel_ach_unlock {
    uint32_t size;
    uint32_t id;
    uint32_t points;
    uint32_t unlocked_count; /* of this title when this one unlocked, itself included */
    uint32_t total_count;
    char title[128];
    char description[256];
};

/* Loads the set at `set_path` and what the player already unlocked from `progress_path`, which
 * does not have to exist yet. Closes whatever was open. A progress file that is not a progress
 * file is renamed to "<progress_path>.damaged" and the title starts with nothing unlocked. One
 * that is there but can not be opened is left alone: nothing is saved in this session. */
int peel_ach_open(const char* set_path, const char* progress_path, peel_ach_read_fn read);

/* Checks every locked achievement once. Each unlock is written to the progress file before
 * this returns; if that fails it is tried again later and on close. Does nothing if no set is
 * open, and skips the frame if `read` fails: when it works again the engine starts over as
 * after peel_ach_reset. */
void peel_ach_frame(void);

/* Takes the oldest unlock nobody has been told about yet. Returns 1 and fills `out`, or 0. */
int peel_ach_next_unlock(struct peel_ach_unlock* out);

/* One achievement of the open set, for a list. Starts with its size like peel_ach_unlock. */
struct peel_ach_item {
    uint32_t size;
    uint32_t id;
    uint32_t points;
    uint32_t unlocked;        /* 1 or 0 */
    int64_t unlock_time;      /* seconds since 1970 (UTC), 0 while locked */
    uint32_t progress_value;  /* only meaningful if progress_target is not 0 */
    uint32_t progress_target; /* 0: this achievement does not measure progress */
    char title[128];
    char description[256];
};

/* The number of achievements in the open set, 0 if none is open. */
uint32_t peel_ach_count(void);

/* Fills `out` with achievement `index` (0 to count - 1, in the order of the set) as it stands
 * after the last frame. Returns 1, or 0 if there is no such achievement. */
int peel_ach_item(uint32_t index, struct peel_ach_item* out);

/* Call after a savestate was loaded or the game was reset. Unlocks are kept. */
void peel_ach_reset(void);

void peel_ach_close(void);

/* Why the last peel_ach_open failed, or "". Valid until the next call into this interface. */
const char* peel_ach_last_error(void);

#ifdef __cplusplus
}
#endif

#endif
