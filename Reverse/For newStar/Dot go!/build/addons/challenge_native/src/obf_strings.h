#pragma once

enum {
	CTF_STR_CHECK_FLAG = 0,
	CTF_STR_INPUT = 1,
	CTF_STR_ADD_POINT = 2,
	CTF_STR_CONSUME_TRIGGER = 3,
	CTF_STR_GET_SCORE = 4,
	CTF_STR_RESET = 5,
	CTF_STR_COUNT
};

// Returns a malloc'ed, NUL-terminated plaintext string, or nullptr on failure.
// The caller must pass it to ctf_str_free() when done.
char *ctf_str(int id);

// Wipes and frees a string returned by ctf_str().
void ctf_str_free(char *s);
