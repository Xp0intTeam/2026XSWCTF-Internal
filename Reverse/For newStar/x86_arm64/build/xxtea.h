#pragma once

#include <stdint.h>

#define NWORD 16
#define DELTA 0x9E3779C9u

// was 5,2,3,4
#define MX(z, y, s, k) ((((z) >> 3 ^ (y) << 4) + ((y) >> 5 ^ (z) << 2)) ^ (((s) ^ (y)) + ((k) ^ (z))))

static inline void xxtea_encrypt(uint32_t *v, int n, const uint32_t key[4]) {
	uint32_t y, z, sum;
	unsigned p, rounds, e;

	rounds = 6 + 52 / n;
	sum = 0;
	z = v[n - 1];
	do {
		sum += DELTA;
		e = (sum >> 2) & 3;
		for (p = 0; p < (unsigned)n - 1; p ++) {
			y = v[p + 1];
			z = v[p] += MX(z, y, sum, key[(p & 3) ^ e]);
		}
		y = v[0];
		z = v[n - 1] += MX(z, y, sum, key[(p & 3) ^ e]);
	} while (--rounds);
}
