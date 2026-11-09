#include "payload_loader.h"

#ifdef _WIN32

extern "C" int ctf_check_flag(const unsigned char *in, size_t len);

extern "C" int ctf_payload_check(const unsigned char *in, size_t len) {
	return ctf_check_flag(in, len);
}

#else

#include <cerrno>
#include <cstdint>
#include <cstring>
#include <mutex>

#include <sys/mman.h>
#include <sys/syscall.h>
#include <unistd.h>

#include <godot_cpp/classes/aes_context.hpp>
#include <godot_cpp/variant/packed_byte_array.hpp>

#include "payload_blob.h"

#ifndef MFD_CLOEXEC
#define MFD_CLOEXEC 0x0001U
#endif
#ifndef MFD_EXEC
#define MFD_EXEC 0x0010U
#endif

#ifndef __NR_memfd_create
#if defined(__aarch64__)
#define __NR_memfd_create 279
#elif defined(__x86_64__)
#define __NR_memfd_create 319
#endif
#endif

using namespace godot;

namespace {

void __attribute__((noinline)) build_payload_key(uint8_t *key) {
	for (int i = 0; i < 8; ++i) {
		key[i] = kPayloadKey0[i] ^ 0x5A;
		key[8 + i] = kPayloadKey1[i] ^ 0xA5;
		key[16 + i] = kPayloadKey2[i] ^ 0x3C;
		key[24 + i] = kPayloadKey3[i] ^ 0xC3;
	}
}

void __attribute__((noinline)) build_payload_iv(uint8_t *iv) {
	for (int i = 0; i < 8; ++i) {
		iv[i] = kPayloadIv0[i] ^ 0x69;
		iv[8 + i] = kPayloadIv1[i] ^ 0x96;
	}
}

} // namespace

extern "C" int ctf_payload_check(const unsigned char *in, size_t len) {
	static std::once_flag once;
	static int (*fn)(const unsigned char *, size_t) = nullptr;

	std::call_once(once, []() {
		PackedByteArray key;
		key.resize(32);
		build_payload_key(key.ptrw());

		PackedByteArray iv;
		iv.resize(16);
		build_payload_iv(iv.ptrw());

		PackedByteArray cipher;
		cipher.resize(kPayloadCipherLen);
		std::memcpy(cipher.ptrw(), kPayloadCipher, kPayloadCipherLen);

		Ref<AESContext> aes;
		aes.instantiate();
		if (aes.is_null()) {
			return;
		}
		if (aes->start(AESContext::MODE_CBC_DECRYPT, key, iv) != OK) {
			return;
		}
		PackedByteArray plain = aes->update(cipher);
		aes->finish();
		if (plain.size() < static_cast<int>(kPayloadLen)) {
			std::memset(plain.ptrw(), 0, plain.size());
			return;
		}

		int fd = static_cast<int>(syscall(__NR_memfd_create, "x",
				static_cast<unsigned int>(MFD_CLOEXEC | MFD_EXEC)));
		if (fd < 0 && errno == EINVAL) {
			fd = static_cast<int>(syscall(__NR_memfd_create, "x",
					static_cast<unsigned int>(MFD_CLOEXEC)));
		}
		if (fd < 0) {
			std::memset(plain.ptrw(), 0, plain.size());
			return;
		}

		const uint8_t *src = plain.ptr();
		size_t remaining = kPayloadLen;
		bool ok = true;
		while (remaining > 0) {
			const ssize_t written = write(fd, src, remaining);
			if (written < 0 && errno == EINTR) {
				continue;
			}
			if (written <= 0) {
				ok = false;
				break;
			}
			src += written;
			remaining -= static_cast<size_t>(written);
		}

		if (ok) {
			void *mem = mmap(nullptr, kPayloadLen, PROT_READ | PROT_EXEC, MAP_PRIVATE, fd, 0);
			if (mem != MAP_FAILED) {
				__builtin___clear_cache(static_cast<char *>(mem),
						static_cast<char *>(mem) + kPayloadLen);
				fn = reinterpret_cast<int (*)(const unsigned char *, size_t)>(
						static_cast<uint8_t *>(mem) + kPayloadEntry);
			}
		}

		close(fd);
		std::memset(plain.ptrw(), 0, plain.size());
	});

	if (fn == nullptr) {
		return 0;
	}
	return fn(in, len);
}

#endif
