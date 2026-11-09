#include <stdint.h>
#include <stdio.h>
#include "config.h"

int main(void) {
	uint8_t key[] = GEN_KEY;
	uint8_t enc[] = GEN_FLAG;
	uint8_t size = sizeof(enc) - 1;
	for (uint32_t i = 0; i < size; i ++) {
		enc[i] ^= key[i % (sizeof(key) - 1)];
	}
	printf("{");
	for (uint32_t i = 0; i < size; i ++) {
		printf("0x%0hhx, ", enc[i]);
	}
	printf("}");
	return 0;
}
