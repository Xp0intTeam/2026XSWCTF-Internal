/*
 * Freestanding flag check payload.
 *
 * Verification runs the AES-256-CBC encryption direction:
 *   stored C = AES_CBC_Encrypt(flag_inner)
 *   check(input) = AES_CBC_Encrypt(input) == C
 *
 * The plaintext is never reconstructed here, so a debugger that dumps the
 * comparison stack only sees ciphertext.
 *
 * This file is compiled into a position-independent flat binary, encrypted,
 * and loaded into an executable memfd at runtime.  It must not reference any
 * external symbol: no libc, no Godot, no relocations.
 */
#include <stddef.h>

#include "flag_payload_data.h"

typedef unsigned char u8;

static void add_round_key(u8 *s, const u8 *rk) {
	for (int i = 0; i < 16; ++i) {
		s[i] ^= rk[i];
	}
}

static u8 gmul(u8 a, u8 b) {
	u8 p = 0;
	for (int i = 0; i < 8; ++i) {
		if (b & 1) {
			p ^= a;
		}
		u8 hi = (u8)(a & 0x80);
		a = (u8)(a << 1);
		if (hi) {
			a ^= 0x1B;
		}
		b >>= 1;
	}
	return p;
}

static void sub_bytes(u8 *s) {
	for (int i = 0; i < 16; ++i) {
		s[i] = kSbox[s[i]];
	}
}

static void shift_rows(u8 *s) {
	u8 t[16];
	for (int r = 0; r < 4; ++r) {
		for (int c = 0; c < 4; ++c) {
			t[r + 4 * c] = s[r + 4 * ((c + r) & 3)];
		}
	}
	for (int i = 0; i < 16; ++i) {
		s[i] = t[i];
	}
}

static void mix_columns(u8 *s) {
	for (int c = 0; c < 4; ++c) {
		u8 *col = s + 4 * c;
		u8 a0 = col[0], a1 = col[1], a2 = col[2], a3 = col[3];
		col[0] = gmul(a0, 2) ^ gmul(a1, 3) ^ a2 ^ a3;
		col[1] = a0 ^ gmul(a1, 2) ^ gmul(a2, 3) ^ a3;
		col[2] = a0 ^ a1 ^ gmul(a2, 2) ^ gmul(a3, 3);
		col[3] = gmul(a0, 3) ^ a1 ^ a2 ^ gmul(a3, 2);
	}
}

static void encrypt_block(u8 *s) {
	add_round_key(s, kRoundKeys);
	for (int r = 1; r <= 13; ++r) {
		sub_bytes(s);
		shift_rows(s);
		mix_columns(s);
		add_round_key(s, kRoundKeys + 16 * r);
	}
	sub_bytes(s);
	shift_rows(s);
	add_round_key(s, kRoundKeys + 16 * 14);
}

static int consttime_eq(const u8 *a, const u8 *b, int n) {
	u8 d = 0;
	for (int i = 0; i < n; ++i) {
		d |= (u8)(a[i] ^ b[i]);
	}
	return d == 0;
}

int ctf_check_flag(const u8 *in, size_t len) {
	if (len != (size_t)kFlagLen) {
		return 0;
	}
	for (int i = 0; i < 5; ++i) {
		if (in[i] != kFlagPrefix[i]) {
			return 0;
		}
	}
	if (in[kFlagLen - 1] != kFlagSuffix[0]) {
		return 0;
	}

	u8 out[32];
	u8 prev[16];
	for (int i = 0; i < 16; ++i) {
		prev[i] = kIv[i];
	}
	for (int b = 0; b < 2; ++b) {
		u8 block[16];
		for (int i = 0; i < 16; ++i) {
			block[i] = in[5 + 16 * b + i] ^ prev[i];
		}
		encrypt_block(block);
		for (int i = 0; i < 16; ++i) {
			out[16 * b + i] = block[i];
			prev[i] = block[i];
		}
	}

	return consttime_eq(out, kCipher, kInnerLen);
}
