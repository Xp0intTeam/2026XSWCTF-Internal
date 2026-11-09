package main

import "math/bits"

const (
	blockSize = 16
	bodySize  = 32
)

type roundKeys [32]uint32
type block [4]uint32

type cipher struct {
	rk roundKeys
}

func loadMasterKey() [4]uint32 {
	var k [4]uint32
	for i := range k {
		k[i] = masterKeyA[i] ^ masterKeyB[i]
	}
	return k
}

func newCipher(key [4]uint32) cipher {
	var k [36]uint32
	for i := 0; i < 4; i++ {
		k[i] = key[i] ^ roundFK[i]
	}
	var rk roundKeys
	for i := 0; i < 32; i++ {
		v := k[i] ^ tKey(k[i+1]^k[i+2]^k[i+3]^roundCK[i])
		rk[i] = v
		k[i+4] = v
	}
	wipe32(k[:])
	return cipher{rk: rk}
}

func s4(x uint32) uint32 {
	return uint32(sbox[byte(x>>24)])<<24 |
		uint32(sbox[byte(x>>16)])<<16 |
		uint32(sbox[byte(x>>8)])<<8 |
		uint32(sbox[byte(x)])
}

func lRound(x uint32) uint32 {
	return x ^ bits.RotateLeft32(x, 2) ^ bits.RotateLeft32(x, 10) ^
		bits.RotateLeft32(x, 18) ^ bits.RotateLeft32(x, 24)
}

func lKey(x uint32) uint32 {
	return x ^ bits.RotateLeft32(x, 13) ^ bits.RotateLeft32(x, 23)
}

func tRound(x uint32) uint32 { return lRound(s4(x)) }
func tKey(x uint32) uint32   { return lKey(s4(x)) }

func cryptWords(in block, rk *roundKeys) block {
	var x [36]uint32
	x[0], x[1], x[2], x[3] = in[0], in[1], in[2], in[3]
	for i := 0; i < 32; i++ {
		x[i+4] = x[i] ^ tRound(x[i+1]^x[i+2]^x[i+3]^rk[i])
	}
	return block{x[35], x[34], x[33], x[32]}
}

func loadBlock(src []byte) block {
	return block{
		uint32(src[0])<<24 | uint32(src[1])<<16 | uint32(src[2])<<8 | uint32(src[3]),
		uint32(src[4])<<24 | uint32(src[5])<<16 | uint32(src[6])<<8 | uint32(src[7]),
		uint32(src[8])<<24 | uint32(src[9])<<16 | uint32(src[10])<<8 | uint32(src[11]),
		uint32(src[12])<<24 | uint32(src[13])<<16 | uint32(src[14])<<8 | uint32(src[15]),
	}
}

func storeBlock(dst []byte, w block) {
	for i := 0; i < 4; i++ {
		dst[i*4] = byte(w[i] >> 24)
		dst[i*4+1] = byte(w[i] >> 16)
		dst[i*4+2] = byte(w[i] >> 8)
		dst[i*4+3] = byte(w[i])
	}
}

func (c *cipher) encryptBlock(dst, src []byte) {
	storeBlock(dst, cryptWords(loadBlock(src), &c.rk))
}

// encryptMode applies standard SM4-CBC to two 16-byte blocks.
func (c *cipher) encryptMode(body []byte) [bodySize]byte {
	var p0 [blockSize]byte
	copy(p0[:], body[:blockSize])
	for i := 0; i < blockSize; i++ {
		p0[i] ^= ivBlock[i]
	}
	var c0 [blockSize]byte
	c.encryptBlock(c0[:], p0[:])

	var p1 [blockSize]byte
	copy(p1[:], body[blockSize:])
	for i := 0; i < blockSize; i++ {
		p1[i] ^= c0[i]
	}
	var c1 [blockSize]byte
	c.encryptBlock(c1[:], p1[:])

	var out [bodySize]byte
	copy(out[:blockSize], c0[:])
	copy(out[blockSize:], c1[:])
	return out
}
