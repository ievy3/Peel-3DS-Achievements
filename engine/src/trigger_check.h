#ifndef PEEL_ACH_TRIGGER_CHECK_H
#define PEEL_ACH_TRIGGER_CHECK_H

#ifdef __cplusplus
extern "C" {
#endif

/* Like rc_trigger_size(): the size the trigger needs, or a negative rcheevos error. On success
 * `parsed_length` is the number of characters of `memaddr` that make up the trigger; anything
 * after them was not read. */
int peel_ach_trigger_check(const char* memaddr, int* parsed_length);

#ifdef __cplusplus
}
#endif

#endif
