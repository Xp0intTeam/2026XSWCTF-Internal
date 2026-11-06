#include <stdio.h>
#include <stdint.h>
#include <string.h>

#include "table.h"

#define BUF_SIZE 256

/* 链式哈希的初始状态,与 gen.py 中 IV 保持一致 */
static const uint8_t IV[4] = {0x58, 0x53, 0x57, 0x43}; /* "XSWC" */

static const uint32_t K[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
    0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
    0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
    0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
    0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
    0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
};

static uint32_t rotr(uint32_t x, int n)
{
    return (x >> n) | (x << (32 - n));
}

static void sha256_block(uint32_t H[8], const uint8_t p[64])
{
    uint32_t w[64];
    uint32_t a, b, c, d, e, f, g, h;
    int i;

    for (i = 0; i < 16; i++)
        w[i] = ((uint32_t)p[4 * i] << 24) | ((uint32_t)p[4 * i + 1] << 16) |
               ((uint32_t)p[4 * i + 2] << 8) | (uint32_t)p[4 * i + 3];
    for (i = 16; i < 64; i++)
    {
        uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
        uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }

    a = H[0]; b = H[1]; c = H[2]; d = H[3];
    e = H[4]; f = H[5]; g = H[6]; h = H[7];

    for (i = 0; i < 64; i++)
    {
        uint32_t S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        uint32_t ch = (e & f) ^ (~e & g);
        uint32_t t1 = h + S1 + ch + K[i] + w[i];
        uint32_t S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t t2 = S0 + maj;

        h = g; g = f; f = e; e = d + t1;
        d = c; c = b; b = a; a = t1 + t2;
    }

    H[0] += a; H[1] += b; H[2] += c; H[3] += d;
    H[4] += e; H[5] += f; H[6] += g; H[7] += h;
}

static void sha256(const uint8_t *data, size_t len, uint8_t out[32])
{
    uint32_t H[8] = {
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
    };
    uint8_t tail[128];
    uint64_t bits = (uint64_t)len * 8;
    size_t full = len & ~(size_t)63;
    size_t t = len - full;
    size_t total;
    int i, j;

    for (i = 0; i < (int)full; i += 64)
        sha256_block(H, data + i);

    memcpy(tail, data + full, t);
    tail[t++] = 0x80;
    total = (t <= 56) ? 64 : 128;
    memset(tail + t, 0, total - t - 8);
    for (j = 0; j < 8; j++)
        tail[total - 1 - j] = (uint8_t)(bits >> (8 * j));
    sha256_block(H, tail);
    if (total == 128)
        sha256_block(H, tail + 64);

    for (i = 0; i < 8; i++)
    {
        out[4 * i] = (uint8_t)(H[i] >> 24);
        out[4 * i + 1] = (uint8_t)(H[i] >> 16);
        out[4 * i + 2] = (uint8_t)(H[i] >> 8);
        out[4 * i + 3] = (uint8_t)H[i];
    }
}

/*
 * 核心考点:链式单向哈希 + 逐字节比对。
 * state 每吃进一个输入字节,就与旧 state 拼接后过一次 SHA256,
 * 截断取前 4 字节作为新 state,再与 expected[i] 比对,不匹配立即退出。
 * SHA256 单向,expected 表里没有明文,静态分析逆不出来;
 * 但链上每个位置只有 256 种候选字节,从第 0 字节起逐字节爆破即可恢复完整输入。
 */
static int check(const char *input)
{
    uint8_t state[4], buf[5], dg[32];
    size_t i;

    memcpy(state, IV, 4);
    for (i = 0; i < FLAG_LEN; i++)
    {
        memcpy(buf, state, 4);
        buf[4] = (uint8_t)input[i];
        sha256(buf, 5, dg);
        memcpy(state, dg, 4);
        if (memcmp(state, expected[i], 4) != 0)
            return 0;
    }
    return input[FLAG_LEN] == '\0';
}

int main(void)
{
    char buf[BUF_SIZE];

    setvbuf(stdout, NULL, 2, 0); /* _IONBF */

    puts("=== HashLock ===");

    while (1)
    {
        printf("serial: ");
        if (fgets(buf, sizeof(buf), stdin) == NULL)
            return 0;

        buf[strcspn(buf, "\r\n")] = '\0';

        if (check(buf))
        {
            puts("Correct! The serial itself is the flag.");
            return 0;
        }
        puts("Wrong.");
    }
}
