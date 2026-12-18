/* Exercises the C interface the way the Peel frontend uses it. Written in C so that the header
 * is known to compile as C. */

#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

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

static int memory_fails;
static unsigned char code_byte; /* what the game's code at 0x00100000 reads as */

static int read_memory(uint32_t address, void* out, uint32_t size) {
    unsigned char* bytes = out;
    uint32_t i;
    if (memory_fails) {
        return 9;
    }
    for (i = 0; i < size; ++i) {
        uint32_t at = address + i;
        bytes[i] = at >= BASE && at - BASE < sizeof memory ? memory[at - BASE]
                   : at >= 0x00100000u && at < 0x00100004u ? code_byte : 0;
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
    struct peel_ach_item item;
    int frame;

    if (argc != 3 && argc != 4) {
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
    memset(&item, 0, sizeof item);
    item.size = sizeof item;
    CHECK(peel_ach_count() == 0);
    CHECK(peel_ach_item(0, &item) == 0);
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

    /* The list: in the order of the set, as things stand now. */
    CHECK(peel_ach_count() == 3);
    CHECK(peel_ach_item(0, &item) == 1);
    CHECK(item.id == 1 && item.unlocked == 1 && item.unlock_time > 0 && item.points == 5);
    CHECK(strcmp(item.title, "First Steps") == 0);
    CHECK(peel_ach_item(1, &item) == 1);
    CHECK(item.id == 2 && item.unlocked == 0 && item.unlock_time == 0);
    CHECK(item.progress_target == 100 && item.progress_value == 0); /* its trigger measures */
    memory[0x2344] = 37;
    peel_ach_frame();
    CHECK(peel_ach_item(1, &item) == 1 && item.progress_value == 37);
    memory[0x2344] = 0;
    peel_ach_frame();
    CHECK(peel_ach_item(2, &item) == 1 && item.id == 3 && item.progress_target == 0);
    CHECK(peel_ach_item(3, &item) == 0);
    item.size = 8;
    CHECK(peel_ach_item(0, &item) == 0);
    item.size = sizeof item;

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
    CHECK(unlock.unlocked_count == 2); /* 1 from the first session, and this one */
    CHECK(peel_ach_next_unlock(&unlock) == 1);
    CHECK(unlock.id == 3);
    CHECK(unlock.unlocked_count == 3);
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
        CHECK(unlock.unlocked_count == (uint32_t)frame); /* as it was at that unlock */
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

    /* Memory that can not be read is not memory full of zeros. Here a counter is at 37; the
     * read fails for a while (the title restarts) and comes back at 0. "Was above 0, is 0"
     * must not fire on either edge. */
    remove(progress);
    remove(damaged);
    snprintf(missing, sizeof missing, "%s/0004000000FFFF01.json", argv[2]);
    write_text(missing, "{\"format\":1,\"title_id\":\"0004000000FFFF01\",\"title\":\"T\",\"achievements\":["
                        "{\"id\":1,\"title\":\"Zero\",\"description\":\"d\",\"points\":1,"
                        "\"trigger\":\"d0xH08012340>0_0xH08012340=0\"}]}");
    memset(memory, 0, sizeof memory);
    memory[0x2340] = 37;
    CHECK(peel_ach_open(missing, progress, read_memory) == PEEL_ACH_OK);
    for (frame = 0; frame < 3; ++frame) {
        peel_ach_frame();
    }
    memory_fails = 1;
    for (frame = 0; frame < 3; ++frame) {
        peel_ach_frame();
    }
    CHECK(peel_ach_next_unlock(&unlock) == 0);
    memory_fails = 0;
    memory[0x2340] = 0;
    for (frame = 0; frame < 3; ++frame) {
        peel_ach_frame();
    }
    CHECK(peel_ach_next_unlock(&unlock) == 0);
    /* And it still works afterwards. */
    memory[0x2340] = 5;
    peel_ach_frame();
    memory[0x2340] = 0;
    peel_ach_frame();
    CHECK(peel_ach_next_unlock(&unlock) == 1);
    peel_ach_close();

    /* A trigger with text after its end is refused, not cut short. */
    write_text(missing, "{\"format\":1,\"title_id\":\"0004000000FFFF01\",\"title\":\"T\",\"achievements\":["
                        "{\"id\":1,\"title\":\"Cut\",\"description\":\"d\",\"points\":1,"
                        "\"trigger\":\"0xH08012340=1 _0xH08012341=2\"}]}");
    CHECK(peel_ach_open(missing, progress, read_memory) == PEEL_ACH_BAD_SET);
    CHECK(strstr(peel_ach_last_error(), "character 14") != NULL);
    write_text(missing, "{\"format\":1,\"title_id\":\"0004000000FFFF01\",\"title\":\"T\",\"achievements\":["
                        "{\"id\":1,\"title\":\"Cut\",\"description\":\"d\",\"points\":1,"
                        "\"trigger\":\"0xH08012340=1&&0xH08012341=2\"}]}");
    CHECK(peel_ach_open(missing, progress, read_memory) == PEEL_ACH_BAD_SET);
    remove(missing);

    /* A progress file that is there but can not be opened is left exactly as it is. */
    remove(progress);
    CHECK(mkdir(progress, 0755) == 0); /* a directory opens for nobody as a file */
    memset(memory, 0, sizeof memory);
    CHECK(peel_ach_open(argv[1], progress, read_memory) == PEEL_ACH_OK);
    peel_ach_frame();
    memory[0x2340] = 1;
    peel_ach_frame();
    CHECK(peel_ach_next_unlock(&unlock) == 1);
    peel_ach_close();
    CHECK(rmdir(progress) == 0); /* still an empty directory: nothing was put in its place */
    CHECK(!file_exists(damaged));

    remove(progress);
    remove(damaged);

    /* The smoke set of tools/make_smoke_set.py: unlocks by itself, in a known number of
     * frames, and its memory achievement only where the game's code can be read. */
    if (argc == 4) {
        int seen[4] = {0, 0, 0, 0};
        memset(memory, 0, sizeof memory);
        code_byte = 0xE1;
        CHECK(peel_ach_open(argv[3], progress, read_memory) == PEEL_ACH_OK);
        for (frame = 1; frame <= 1000; ++frame) {
            peel_ach_frame();
            while (peel_ach_next_unlock(&unlock)) {
                CHECK(unlock.id >= 1 && unlock.id <= 3);
                seen[unlock.id & 3] = frame;
            }
        }
        CHECK(seen[1] >= 300 && seen[1] <= 302);
        CHECK(seen[2] >= 600 && seen[2] <= 602);
        CHECK(seen[3] >= 900 && seen[3] <= 902);
        peel_ach_close();

        /* Without readable code only the two frame counters unlock. */
        remove(progress);
        code_byte = 0;
        CHECK(peel_ach_open(argv[3], progress, read_memory) == PEEL_ACH_OK);
        seen[1] = seen[2] = seen[3] = 0;
        for (frame = 1; frame <= 1000; ++frame) {
            peel_ach_frame();
            while (peel_ach_next_unlock(&unlock)) {
                seen[unlock.id & 3] = frame;
            }
        }
        CHECK(seen[1] && !seen[2] && seen[3]);
        peel_ach_close();
        remove(progress);
    }

    if (failures) {
        fprintf(stderr, "%d check(s) failed\n", failures);
        return 1;
    }
    puts("all checks passed");
    return 0;
}
