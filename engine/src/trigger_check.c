/* rc_trigger_size() accepts a trigger as soon as its beginning parses and ignores whatever
 * follows: "0xH1234=1 _0xH1235=2" is taken as "0xH1234=1". This does the same parse and also
 * says where it stopped, so that the engine can refuse such a trigger. It needs rcheevos'
 * internal header, which is C only. */

#include "trigger_check.h"

#include "rc_internal.h"

int peel_ach_trigger_check(const char* memaddr, int* parsed_length) {
  const char* start = memaddr;
  rc_trigger_with_memrefs_t* trigger;
  rc_preparse_state_t preparse;
  int result;

  rc_init_preparse_state(&preparse);
  trigger = RC_ALLOC(rc_trigger_with_memrefs_t, &preparse.parse);
  rc_parse_trigger_internal(&trigger->trigger, &memaddr, &preparse.parse);
  rc_preparse_alloc_memrefs(NULL, &preparse);
  rc_destroy_preparse_state(&preparse);

  result = preparse.parse.offset;
  *parsed_length = result < 0 ? 0 : (int)(memaddr - start);
  return result;
}
