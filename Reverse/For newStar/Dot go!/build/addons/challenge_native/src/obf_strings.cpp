#include "obf_strings.h"

#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>

#include <godot_cpp/classes/aes_context.hpp>
#include <godot_cpp/variant/packed_byte_array.hpp>

#include "obf_strings_blob.h"

using namespace godot;

namespace {

constexpr uint8_t MASTER_XOR = 0xA7;

void secure_zero(void *p, size_t n) {
	volatile unsigned char *v = static_cast<volatile unsigned char *>(p);
	while (n--) {
		*v++ = 0;
	}
}

void derive_key(const uint8_t master[32], int id, uint8_t key[32]) {
	uint32_t x = static_cast<uint32_t>(id) * 0x9E3779B1u;
	for (int i = 0; i < 32; ++i) {
		x = x * 1664525u + 1013904223u;
		key[i] = master[i] ^ static_cast<uint8_t>(x >> 24);
	}
}

} // namespace

char *ctf_str(int id) {
	if (id < 0 || id >= CTF_STR_COUNT) {
		return nullptr;
	}

	uint8_t master[32];
	for (int i = 0; i < 32; ++i) {
		master[i] = kStringMasterX[i] ^ MASTER_XOR;
	}

	uint8_t key[32];
	derive_key(master, id, key);

	const unsigned int offset = kStringOffsets[id];
	const unsigned int length = kStringLengths[id];
	PackedByteArray cipher;
	cipher.resize(length);
	std::memcpy(cipher.ptrw(), kStringBlob + offset, length);

	PackedByteArray key_array;
	key_array.resize(32);
	std::memcpy(key_array.ptrw(), key, 32);

	PackedByteArray iv;
	Ref<AESContext> aes;
	aes.instantiate();

	char *out = nullptr;
	if (!aes.is_null() && aes->start(AESContext::MODE_ECB_DECRYPT, key_array, iv) == OK) {
		PackedByteArray plain = aes->update(cipher);
		aes->finish();
		if (plain.size() >= 16) {
			const int pad = plain[plain.size() - 1];
			bool padding_ok = pad >= 1 && pad <= 16 && pad <= plain.size();
			for (int i = 0; padding_ok && i < pad; ++i) {
				if (plain[plain.size() - 1 - i] != pad) {
					padding_ok = false;
				}
			}
			if (padding_ok) {
				const size_t n = plain.size() - pad;
				out = static_cast<char *>(std::malloc(n + 1));
				if (out != nullptr) {
					std::memcpy(out, plain.ptr(), n);
					out[n] = '\0';
				}
			}
		}
		secure_zero(plain.ptrw(), plain.size());
	}

	secure_zero(key, sizeof(key));
	secure_zero(key_array.ptrw(), key_array.size());
	secure_zero(master, sizeof(master));
	secure_zero(cipher.ptrw(), cipher.size());
	return out;
}

void ctf_str_free(char *s) {
	if (s == nullptr) {
		return;
	}
	const size_t n = std::strlen(s);
	secure_zero(s, n + 1);
	std::free(s);
}
