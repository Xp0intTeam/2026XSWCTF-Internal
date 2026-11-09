package main

import "encoding/binary"

// sealed is a runtime-encrypted string literal. The backing bytes are whole
// 16-byte ciphertext blocks; reveal() decrypts one literal at the point of
// use. The plaintext block starts with a length byte followed by random
// padding, so the stored form does not leak the plaintext length.
type sealed struct {
	iv   [16]byte
	data []byte
}

func mix64(z uint64) uint64 {
	z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9
	z = (z ^ (z >> 27)) * 0x94D049BB133111EB
	return z ^ (z >> 31)
}

func deriveRoundKeys(master uint64) [12]uint64 {
	var out [12]uint64
	st := master
	for i := range out {
		st += 0x9E3779B97F4A7C15
		out[i] = mix64(st)
	}
	return out
}

func sealBlock(dst, src []byte, keys [12]uint64, decrypt bool) {
	l := binary.BigEndian.Uint64(src[:8])
	r := binary.BigEndian.Uint64(src[8:])
	if !decrypt {
		for _, k := range keys {
			l, r = r, l^mix64(r^k)
		}
	} else {
		for i := len(keys) - 1; i >= 0; i-- {
			l, r = r^mix64(l^keys[i]), l
		}
	}
	binary.BigEndian.PutUint64(dst[:8], l)
	binary.BigEndian.PutUint64(dst[8:], r)
}

//go:noinline
func reveal(s sealed) string {
	if len(s.data) == 0 || len(s.data)%16 != 0 {
		return ""
	}
	// Reconstruct the split key and derive round keys on the stack, only
	// for this call. No package-level round-key table is kept.
	var kb [4]uint64
	for i := range kb {
		kb[i] = stringKeyA[i] ^ stringKeyB[i]
	}
	master := kb[0] ^ kb[1] ^ kb[2] ^ kb[3] ^ 0x0D8D5A5E5EA1C0DE
	keys := deriveRoundKeys(master)
	wipe64(kb[:])

	plain := make([]byte, len(s.data))
	var prev, cur, block [16]byte
	prev = s.iv
	for off := 0; off < len(s.data); off += 16 {
		copy(cur[:], s.data[off:off+16])
		sealBlock(block[:], cur[:], keys, true)
		for i := 0; i < 16; i++ {
			plain[off+i] = block[i] ^ prev[i]
		}
		prev = cur
	}
	wipe64(keys[:])
	wipeBytes(block[:])
	n := int(plain[0])
	if 1+n > len(plain) {
		n = 0
	}
	out := string(plain[1 : 1+n])
	wipeBytes(plain)
	return out
}
