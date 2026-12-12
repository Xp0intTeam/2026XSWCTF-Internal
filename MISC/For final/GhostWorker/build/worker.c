/*
 * GhostWorker -- resident audit-vault worker.
 *
 * 设计约定（故意保持朴素、便于内存镜像里的静态分析）：
 *   - 零外部依赖：SHA-256 用纯标准 C 实现，构建方式为
 *     musl-gcc -static -O1 -fno-inline，不混淆、不加壳、不 strip。
 *   - 进程启动后把自己伪装成内核线程名（prctl + argv[0] 覆写），
 *     并把原始命令行与全部环境变量一次性清零。
 *   - 在堆上常驻一个带固定魔数的 struct vault_ctx，保存
 *     session_id / seed / mask；密钥派生算法 gw_derive_key()
 *     保留在可执行体内（内存镜像里 dump 出来即可复刻）。
 *   - 打开已加密的归档，把内容读一遍令其驻留页缓存，随后
 *     unlink 掉路径但保持 fd 打开，最后进入长眠等待取证。
 *
 * 注意：本进程**从不**解密任何东西，明文与 AES 密钥都不会出现在
 * 虚拟机内存中；它只保管派生密钥所需的原材料。
 */
#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/types.h>

#define GW_VAULT_MAGIC   "GWVAULT1"
#define GW_VAULT_VERSION 1u

#define GW_SESSION_LEN   16
#define GW_DIGEST_LEN    32
/* vault 配置文件 = session_id | seed | mask ，共 80 字节 */
#define GW_CFG_LEN       (GW_SESSION_LEN + 2 * GW_DIGEST_LEN)
#define GW_CHUNK         4096

#define GW_FLAG_SEALED   0x00000001u

/*
 * 常驻堆结构，共 128 字节，字段偏移固定：
 *   0x00 magic[8]      "GWVAULT1"
 *   0x08 version       u32
 *   0x0C flags         u32
 *   0x10 pid           u32
 *   0x14 reserved0     u32
 *   0x18 created_at    u64
 *   0x20 session_id[16]
 *   0x30 seed[32]
 *   0x50 mask[32]
 *   0x70 ctx_len       u32
 *   0x74 ctx_check     u32   (80 字节原材料的滚动校验)
 *   0x78 seal[8]             (SHA256(session|seed|mask) 前 8 字节)
 */
struct vault_ctx {
    char     magic[8];
    uint32_t version;
    uint32_t flags;
    uint32_t pid;
    uint32_t reserved0;
    uint64_t created_at;
    uint8_t  session_id[GW_SESSION_LEN];
    uint8_t  seed[GW_DIGEST_LEN];
    uint8_t  mask[GW_DIGEST_LEN];
    uint32_t ctx_len;
    uint32_t ctx_check;
    uint8_t  seal[8];
};

/* ------------------------------------------------------------------ */
/* SHA-256                                                             */
/* ------------------------------------------------------------------ */

struct gw_sha256 {
    uint32_t state[8];
    uint64_t total_bytes;
    uint8_t  block[64];
    size_t   block_used;
};

static const uint32_t sha256_round_k[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u,
    0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u,
    0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
    0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u,
    0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u,
    0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u,
    0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u,
    0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
    0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u
};

static uint32_t gw_rotr32(uint32_t value, unsigned int bits)
{
    return (value >> bits) | (value << (32u - bits));
}

void gw_sha256_init(struct gw_sha256 *ctx)
{
    ctx->state[0] = 0x6a09e667u;
    ctx->state[1] = 0xbb67ae85u;
    ctx->state[2] = 0x3c6ef372u;
    ctx->state[3] = 0xa54ff53au;
    ctx->state[4] = 0x510e527fu;
    ctx->state[5] = 0x9b05688cu;
    ctx->state[6] = 0x1f83d9abu;
    ctx->state[7] = 0x5be0cd19u;
    ctx->total_bytes = 0;
    ctx->block_used = 0;
    memset(ctx->block, 0, sizeof(ctx->block));
}

static void gw_sha256_compress(struct gw_sha256 *ctx, const uint8_t *chunk)
{
    uint32_t w[64];
    uint32_t a, b, c, d, e, f, g, h, t1, t2;
    unsigned int i;

    for (i = 0; i < 16; i++) {
        w[i] = ((uint32_t)chunk[i * 4] << 24) |
               ((uint32_t)chunk[i * 4 + 1] << 16) |
               ((uint32_t)chunk[i * 4 + 2] << 8) |
               ((uint32_t)chunk[i * 4 + 3]);
    }
    for (i = 16; i < 64; i++) {
        uint32_t s0 = gw_rotr32(w[i - 15], 7) ^ gw_rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
        uint32_t s1 = gw_rotr32(w[i - 2], 17) ^ gw_rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }

    a = ctx->state[0];
    b = ctx->state[1];
    c = ctx->state[2];
    d = ctx->state[3];
    e = ctx->state[4];
    f = ctx->state[5];
    g = ctx->state[6];
    h = ctx->state[7];

    for (i = 0; i < 64; i++) {
        uint32_t big_s1 = gw_rotr32(e, 6) ^ gw_rotr32(e, 11) ^ gw_rotr32(e, 25);
        uint32_t choose = (e & f) ^ ((~e) & g);
        uint32_t big_s0 = gw_rotr32(a, 2) ^ gw_rotr32(a, 13) ^ gw_rotr32(a, 22);
        uint32_t majority = (a & b) ^ (a & c) ^ (b & c);

        t1 = h + big_s1 + choose + sha256_round_k[i] + w[i];
        t2 = big_s0 + majority;

        h = g;
        g = f;
        f = e;
        e = d + t1;
        d = c;
        c = b;
        b = a;
        a = t1 + t2;
    }

    ctx->state[0] += a;
    ctx->state[1] += b;
    ctx->state[2] += c;
    ctx->state[3] += d;
    ctx->state[4] += e;
    ctx->state[5] += f;
    ctx->state[6] += g;
    ctx->state[7] += h;
}

void gw_sha256_update(struct gw_sha256 *ctx, const void *data, size_t len)
{
    const uint8_t *in = (const uint8_t *)data;

    ctx->total_bytes += (uint64_t)len;
    while (len > 0) {
        size_t room = sizeof(ctx->block) - ctx->block_used;
        size_t take = (len < room) ? len : room;

        memcpy(ctx->block + ctx->block_used, in, take);
        ctx->block_used += take;
        in += take;
        len -= take;

        if (ctx->block_used == sizeof(ctx->block)) {
            gw_sha256_compress(ctx, ctx->block);
            ctx->block_used = 0;
        }
    }
}

void gw_sha256_final(struct gw_sha256 *ctx, uint8_t out[GW_DIGEST_LEN])
{
    uint64_t bits = ctx->total_bytes * 8u;
    unsigned int i;

    ctx->block[ctx->block_used++] = 0x80;
    if (ctx->block_used > 56) {
        memset(ctx->block + ctx->block_used, 0, sizeof(ctx->block) - ctx->block_used);
        gw_sha256_compress(ctx, ctx->block);
        ctx->block_used = 0;
    }
    memset(ctx->block + ctx->block_used, 0, 56 - ctx->block_used);
    for (i = 0; i < 8; i++)
        ctx->block[56 + i] = (uint8_t)(bits >> (56u - 8u * i));
    gw_sha256_compress(ctx, ctx->block);

    for (i = 0; i < 8; i++) {
        out[i * 4 + 0] = (uint8_t)(ctx->state[i] >> 24);
        out[i * 4 + 1] = (uint8_t)(ctx->state[i] >> 16);
        out[i * 4 + 2] = (uint8_t)(ctx->state[i] >> 8);
        out[i * 4 + 3] = (uint8_t)(ctx->state[i]);
    }
}

void gw_sha256(const void *data, size_t len, uint8_t out[GW_DIGEST_LEN])
{
    struct gw_sha256 ctx;

    gw_sha256_init(&ctx);
    gw_sha256_update(&ctx, data, len);
    gw_sha256_final(&ctx, out);
    memset(&ctx, 0, sizeof(ctx));
}

/* ------------------------------------------------------------------ */
/* vault                                                              */
/* ------------------------------------------------------------------ */

/*
 * 核心密钥派生：SHA256( (seed XOR mask) || session_id )
 * 结果即归档的 AES-256-GCM 密钥（32 字节）。
 */
void gw_derive_key(const struct vault_ctx *ctx, uint8_t key[GW_DIGEST_LEN])
{
    struct gw_sha256 hasher;
    uint8_t mixed[GW_DIGEST_LEN];
    size_t i;

    for (i = 0; i < GW_DIGEST_LEN; i++)
        mixed[i] = (uint8_t)(ctx->seed[i] ^ ctx->mask[i]);

    gw_sha256_init(&hasher);
    gw_sha256_update(&hasher, mixed, sizeof(mixed));
    gw_sha256_update(&hasher, ctx->session_id, GW_SESSION_LEN);
    gw_sha256_final(&hasher, key);

    memset(mixed, 0, sizeof(mixed));
    memset(&hasher, 0, sizeof(hasher));
}

/*
 * 原材料自检封印：SHA256(session_id || seed || mask) 的前 8 字节。
 * 只用来确认堆里的原始材料没被改动，不涉及密钥本身。
 */
void gw_ctx_seal(const struct vault_ctx *ctx, uint8_t seal[8])
{
    struct gw_sha256 hasher;
    uint8_t digest[GW_DIGEST_LEN];

    gw_sha256_init(&hasher);
    gw_sha256_update(&hasher, ctx->session_id, GW_SESSION_LEN);
    gw_sha256_update(&hasher, ctx->seed, GW_DIGEST_LEN);
    gw_sha256_update(&hasher, ctx->mask, GW_DIGEST_LEN);
    gw_sha256_final(&hasher, digest);

    memcpy(seal, digest, 8);
    memset(digest, 0, sizeof(digest));
    memset(&hasher, 0, sizeof(hasher));
}

uint32_t gw_ctx_checksum(const struct vault_ctx *ctx)
{
    const uint8_t *raw = ctx->session_id;
    uint32_t acc = 0x1f0a2b3cu;
    size_t i;

    for (i = 0; i < GW_SESSION_LEN + 2 * GW_DIGEST_LEN; i++)
        acc = (acc * 131u) ^ (uint32_t)raw[i];
    return acc;
}

static int gw_read_cfg(const char *path, uint8_t out[GW_CFG_LEN])
{
    size_t done = 0;
    ssize_t got;
    int fd;

    fd = open(path, O_RDONLY);
    if (fd < 0)
        return -1;

    while (done < GW_CFG_LEN) {
        got = read(fd, out + done, GW_CFG_LEN - done);
        if (got > 0) {
            done += (size_t)got;
            continue;
        }
        if (got == 0)
            break;
        if (errno == EINTR)
            continue;
        close(fd);
        return -1;
    }
    close(fd);
    return (done == GW_CFG_LEN) ? 0 : -1;
}

/*
 * 打开归档、整文件读一遍（让内容落进内核页缓存），再把路径删掉，
 * 只把 fd 留在进程里。返回 fd，失败返回 -1。
 */
static int gw_attach_archive(const char *path)
{
    uint8_t chunk[GW_CHUNK];
    off_t consumed = 0;
    ssize_t got;
    int fd;

    fd = open(path, O_RDONLY);
    if (fd < 0)
        return -1;

    for (;;) {
        got = read(fd, chunk, sizeof(chunk));
        if (got > 0) {
            consumed += got;
            continue;
        }
        if (got == 0)
            break;
        if (errno == EINTR)
            continue;
        close(fd);
        return -1;
    }
    memset(chunk, 0, sizeof(chunk));

    if (consumed <= 0) {
        close(fd);
        return -1;
    }

    (void)lseek(fd, 0, SEEK_SET);
    (void)unlink(path);
    return fd;
}

/*
 * 伪装：内核线程名 + argv[0] 覆写 + 清空原始命令行与环境变量。
 */
static void gw_mask_identity(char **argv, char **envp, const char *name)
{
    char saved_comm[16];
    char saved_argv0[64];
    size_t raw_len = strlen(name);
    size_t comm_len = (raw_len < sizeof(saved_comm) - 1) ? raw_len : (sizeof(saved_comm) - 1);
    size_t argv0_len;
    size_t argv0_cap = 0;
    char *region_end = NULL;
    char **walk;

    memcpy(saved_comm, name, comm_len);
    saved_comm[comm_len] = '\0';

    if (strncmp(saved_comm, "kworker/", 8) == 0 && comm_len + 2 < sizeof(saved_argv0)) {
        saved_argv0[0] = '[';
        memcpy(saved_argv0 + 1, saved_comm, comm_len);
        saved_argv0[1 + comm_len] = ']';
        saved_argv0[2 + comm_len] = '\0';
        argv0_len = comm_len + 2;
    } else {
        memcpy(saved_argv0, saved_comm, comm_len + 1);
        argv0_len = comm_len;
    }

    if (argv != NULL && argv[0] != NULL) {
        argv0_cap = strlen(argv[0]);
        for (walk = argv; *walk != NULL; walk++)
            region_end = *walk + strlen(*walk) + 1;
    }
    if (envp != NULL) {
        for (walk = envp; *walk != NULL; walk++) {
            char *end = *walk + strlen(*walk) + 1;
            if (region_end == NULL || end > region_end)
                region_end = end;
        }
    }
    if (region_end != NULL && argv != NULL && argv[0] != NULL && region_end > argv[0])
        memset(argv[0], 0, (size_t)(region_end - argv[0]));

    (void)prctl(PR_SET_NAME, (unsigned long)saved_comm, 0UL, 0UL, 0UL);

    if (argv != NULL && argv[0] != NULL && argv0_cap > 0) {
        size_t copy = (argv0_len < argv0_cap) ? argv0_len : argv0_cap;

        memcpy(argv[0], saved_argv0, copy);
        argv[0][copy] = '\0';
    }
}

/* 常驻引用，避免编译器把堆上的上下文当垃圾收掉 */
static struct vault_ctx *g_vault = NULL;
static int g_archive_fd = -1;

int main(int argc, char **argv, char **envp)
{
    static const char usage[] = "usage: worker <vault.cfg> <archive.enc> <role a|b>\n";
    const char *cfg_path;
    const char *archive_path;
    const char *role;
    const char *proc_name;
    uint8_t raw[GW_CFG_LEN];

    if (argc < 4) {
        (void)!write(STDERR_FILENO, usage, sizeof(usage) - 1);
        return 2;
    }

    cfg_path = argv[1];
    archive_path = argv[2];
    role = argv[3];
    /* 伪装名只在二进制里，不经过 init 脚本或命令行，避免内存里的脚本把角色直接写出来 */
    proc_name = (role[0] == 'b') ? "syslog-relay" : "kworker/u4:1";

    if (gw_read_cfg(cfg_path, raw) != 0) {
        memset(raw, 0, sizeof(raw));
        return 3;
    }

    g_vault = (struct vault_ctx *)malloc(sizeof(struct vault_ctx));
    if (g_vault == NULL) {
        memset(raw, 0, sizeof(raw));
        return 4;
    }
    memset(g_vault, 0, sizeof(*g_vault));

    memcpy(g_vault->magic, GW_VAULT_MAGIC, 8);
    g_vault->version = GW_VAULT_VERSION;
    g_vault->flags = 0;
    g_vault->pid = (uint32_t)getpid();
    g_vault->reserved0 = 0;
    g_vault->created_at = (uint64_t)time(NULL);
    memcpy(g_vault->session_id, raw, GW_SESSION_LEN);
    memcpy(g_vault->seed, raw + GW_SESSION_LEN, GW_DIGEST_LEN);
    memcpy(g_vault->mask, raw + GW_SESSION_LEN + GW_DIGEST_LEN, GW_DIGEST_LEN);
    g_vault->ctx_len = (uint32_t)sizeof(*g_vault);
    g_vault->ctx_check = gw_ctx_checksum(g_vault);
    gw_ctx_seal(g_vault, g_vault->seal);
    g_vault->flags |= GW_FLAG_SEALED;

    memset(raw, 0, sizeof(raw));
    (void)unlink(cfg_path);

    g_archive_fd = gw_attach_archive(archive_path);
    if (g_archive_fd < 0)
        return 5;

    gw_mask_identity(argv, envp, proc_name);

    for (;;)
        sleep(600);

    return 0;
}
