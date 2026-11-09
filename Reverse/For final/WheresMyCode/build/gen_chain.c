#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "config.h"

int main(void) {
	uint8_t key[] = GEN_KEY;
	uint8_t enc[sizeof(GEN_FLAG)];
	size_t len = sizeof(GEN_FLAG) - 1;
	size_t keylen = sizeof(key) - 1;

	memcpy(enc, GEN_FLAG, sizeof(GEN_FLAG));
	for (size_t i = 0; i < len; i ++) {
		enc[i] ^= key[i % keylen];
	}

	for (size_t i = len; i > 0; i --) {
		printf("\tpush offset g_or_r8_al\n"
		       "\tpush offset g_xor_al_cl\n"
		       "\tpush offset g_xor_al_rsi\n"
		       "\tpush 0x%02x\t\t\t/* cipher[%zu] */\n"
		       "\tpush offset g_pop_rcx\n"
		       "\tpush 0x%02x\t\t\t/* key[%zu] */\n"
		       "\tpush offset g_pop_rax\n"
		       "\tpush offset g_syscall\n"
		       "\tpush offset g_zero_eax\n",
		       enc[i - 1], i - 1,
		       key[(i - 1) % keylen], (i - 1) % keylen);
	}
	return 0;
}
