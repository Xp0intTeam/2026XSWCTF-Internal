#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#include "config.h"
#include "xxtea.h"

static const uint32_t enc[NWORD] = GEN_ENC;

int main(void) {
	const uint32_t key[4] = GEN_KEY;
	uint32_t v[NWORD];

	printf("flag: ");
	fflush(stdout);
	read(0, v, sizeof(v));

	xxtea_encrypt(v, NWORD, key);

	uint32_t fail = 0;
	for (int i = 0; i < NWORD; i ++) {
		fail |= v[i] != enc[i];
	}

	if (fail) {
		puts("try again");
		return 1;
	}

	puts("correct");
	return 0;
}
