/* Exercises the C interface the way the Peel frontend uses it. Written in C so that the header
 * is known to compile as C. */

#include <stdio.h>
#include <string.h>

#include "peel/achievements_c.h"

static int failures;

#define CHECK(condition)                                                                           \
    do {                                                                                           \
        if (!(condition)) {                                                                        \
            ++failures;                                                                            \
            fprintf(stderr, "%s:%d: CHECK failed: %s\n", __FILE__, __LINE__, #condition);          \
        }                                                                                          \
    } while (0)

/* The game's memory: 64 KiB starting at 0x08010000. Everything else is unmapped. */
#define BASE 0x08010000u
static unsigned char memory[0x10000];

static int read_memory(uint32_t address, void* out, uint32_t size) {
    unsigned char* bytes = out;
    uint32_t i;
    for (i = 0; i < size; ++i) {
        uint32_t at = address + i;
        bytes[i] = at >= BASE && at - BASE < sizeof memory ? memory[at - BASE] : 0;
    }
    return 0;
}

static int file_exists(const char* path) {
    FILE* file = fopen(path, "rb");
    if (file) {
        fclose(file);
    }
    return file != NULL;
}

static void write_text(const char* path, const char* text) {
    FILE* file = fopen(path, "wb");
    if (file) {
        fputs(text, file);
        fclose(file);
    }
}

int main(int argc, char** argv) {
    char progress[1024], damaged[1100], missing[1100];
    struct peel_ach_unlock unlock;
    int frame;

    if (argc != 3) {
        fprintf(stderr, "usage: c_api_test <example set> <scratch directory>\n");
        return 2;
    }
    snprintf(progress, sizeof progress, "%s/c_api_progress.json", argv[2]);
    snprintf(damaged, sizeof damaged, "%s.damaged", progress);
    snprintf(missing, sizeof missing, "%s/no_such_set.json", argv[2]);
    remove(progress);
    remove(damaged);

    /* Nothing open: every call is harmless. */
    memset(&unlock, 0, sizeof unlock);
    unlock.size = sizeof unlock;
    peel_ach_frame();
    peel_ach_reset();
    CHECK(peel_ach_next_unlock(&unlock) == 0);
    peel_ach_close();

    CHECK(peel_ach_open(NULL, progress, read_memory) == PEEL_ACH_BAD_ARGUMENT);
    CHECK(peel_ach_open(missing, progress, read_memory) == PEEL_ACH_NO_SET);

    write_text(missing, "{ this is not a set");
    CHECK(peel_ach_open(missing, progress, read_memory) == PEEL_ACH_BAD_SET);
    CHECK(peel_ach_last_error()[0] != '\0');
    remove(missing);

    /* First session: unlock achievement 1. */
    CHECK(peel_ach_open(argv[1], progress, read_memory) == PEEL_ACH_OK);
    CHECK(peel_ach_last_error()[0] == '\0');
    for (frame = 0; frame < 3; ++frame) {
        peel_ach_frame();
    }
    CHECK(peel_ach_next_unlock(&unlock) == 0);
    CHECK(!file_exists(progress)); /* nothing unlocked, nothing written */

    memory[0x2340] = 1;
    peel_ach_frame();
    CHECK(file_exists(progress)); /* written before the frame call returned */
    CHECK(peel_ach_next_unlock(&unlock) == 1);
    CHECK(unlock.size == sizeof unlock);
    CHECK(unlock.id == 1);
    CHECK(unlock.points == 5);
    CHECK(unlock.unlocked_count == 1);
    CHECK(unlock.total_count == 3);
    CHECK(strcmp(unlock.title, "First Steps") == 0);
    CHECK(strcmp(unlock.description, "Finish the tutorial.") == 0);
    CHECK(peel_ach_next_unlock(&unlock) == 0);

    /* A caller built against a smaller struct is refused rather than overrun. */
    unlock.size = 8;
    CHECK(peel_ach_next_unlock(&unlock) == 0);
    unlock.size = sizeof unlock;
    peel_ach_close();

    /* Second session: 1 stays unlocked and is not announced again. */
    memset(memory, 0, sizeof memory);
    CHECK(peel_ach_open(argv[1], progress, read_memory) == PEEL_ACH_OK);
    peel_ach_frame();
    memory[0x2340] = 1;
    peel_ach_frame();
    CHECK(peel_ach_next_unlock(&unlock) == 0);

    /* Two unlock on the same frame and come out in the order of the set. */
    memory[0x2344] = 100;
    memory[0x2350] = 0x00; /* pointer 0x08012400, little-endian */
    memory[0x2351] = 0x24;
    memory[0x2352] = 0x01;
    memory[0x2353] = 0x08;
    memory[0x2410] = 5;
    peel_ach_frame();
    CHECK(peel_ach_next_unlock(&unlock) == 1);
    CHECK(unlock.id == 2);
    CHECK(unlock.unlocked_count == 3);
    CHECK(peel_ach_next_unlock(&unlock) == 1);
    CHECK(unlock.id == 3);
    CHECK(peel_ach_next_unlock(&unlock) == 0);
    peel_ach_close();

    /* All three on one frame, from nothing: still in the order of the set. */
    remove(progress);
    memset(memory, 0, sizeof memory);
    CHECK(peel_ach_open(argv[1], progress, read_memory) == PEEL_ACH_OK);
    peel_ach_frame();
    memory[0x2340] = 1;
    memory[0x2344] = 100;
    memory[0x2351] = 0x24;
    memory[0x2352] = 0x01;
    memory[0x2353] = 0x08;
    memory[0x2410] = 5;
    peel_ach_frame();
    for (frame = 1; frame <= 3; ++frame) {
        CHECK(peel_ach_next_unlock(&unlock) == 1);
        CHECK(unlock.id == (uint32_t)frame);
    }
    CHECK(peel_ach_next_unlock(&unlock) == 0);
    peel_ach_close();

    /* A progress file that can not be read is set aside, not overwritten. */
    write_text(progress, "garbage");
    memset(memory, 0, sizeof memory);
    CHECK(peel_ach_open(argv[1], progress, read_memory) == PEEL_ACH_OK);
    CHECK(file_exists(damaged));
    CHECK(!file_exists(progress));
    peel_ach_frame();
    memory[0x2340] = 1;
    peel_ach_frame();
    CHECK(peel_ach_next_unlock(&unlock) == 1); /* started over with nothing unlocked */
    peel_ach_close();

    remove(progress);
    remove(damaged);

    if (failures) {
        fprintf(stderr, "%d check(s) failed\n", failures);
        return 1;
    }
    puts("all checks passed");
    return 0;
}
