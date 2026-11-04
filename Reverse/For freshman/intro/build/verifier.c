#include <stdint.h>
#include <stdio.h>
#include <unistd.h>
#include "config.h"

uint8_t enc[] = GEN_ENC; // target ciphertext

int main(void) {
	uint8_t key[] = GEN_KEY; // sizeof - 1 = 8, the trailing NUL is not part of the key
	uint8_t in[sizeof(enc)];

	printf("flag: ");
	fflush(stdout);
	read(0, in, sizeof(enc));

	for (size_t i = 0; i < sizeof(enc); i ++) {
		in[i] ^= key[i % (sizeof(key) - 1)];
	}

	for (size_t i = 0; i < sizeof(enc); i ++) {
		if (in[i] != enc[i]) {
			puts("try again");
			return 1;
		}
	}

	puts("correct");
	return 0;
}
