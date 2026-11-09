#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "config.h"
#include "xxtea.h"

int main(void) {
	const uint32_t key[4] = GEN_KEY;
	uint8_t flag[] = GEN_FLAG;
	uint32_t v[NWORD];

	memcpy(v, flag, sizeof(v));
	xxtea_encrypt(v, NWORD, key);

	printf("{");
	for (int i = 0; i < NWORD; i ++) {
		printf("0x%08x, ", v[i]);
	}
	printf("}");
	return 0;
}
