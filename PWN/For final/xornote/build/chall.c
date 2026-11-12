/*  EnigmaNotes  —  glibc 2.39 heap challenge
 *
 *  笔记数据区是明文；加密只用在**块内元数据**上：
 *      tag     = rol(ses,29) ^ ror(g_nonce,37)           明文，show 原样打印
 *      handler = rol(cb ^ ses,11) ^ ror(g_nonce,23)      密文，调用时现场解
 *      cookie  = g_nonce ^ COOKIE_XOR                    调用 handler 前的唯一守卫，不打印
 *
 *  g_nonce 不落任何可读字段：它只在 dadezaizheli() 里作为"系统笔记"的内容存在过一次，
 *  随那次 free 留在堆上（notes[SEED_SLOT] 的指针没清 → UAF 读）。
 *  想拿 RIP 就必须先把它挖出来、算出 cookie 和 session、伪造出合法的 handler 密文。
 *
 *  漏洞：del 只 free 不置空指针 → UAF 读 / UAF 写
 *
 *  块内布局 (note size 记为 S，实际分配 S + 0x60):
 *    [0x00, S)          数据区（明文；free 后前 0x10 变 fd / tcache_key）
 *    [S,    S+0x18)     tag / handler / cookie   <- 受保护，edit 窗口止于 S
 *    [S+0x18, S+0x60)   尾部留白：重叠分配时，重叠笔记自己的元数据（从 S+0x20 起）
 *                       会落在这里，所以这段不能省（见下面的 _Static_assert）
 *
 *  build: make
 */
#define _GNU_SOURCE
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/random.h>

#define MAXN       16
#define MINSZ      0x20
#define MAXSZ      0x500
#define META_SZ    0x60
#define SEED_SZ    0x40
#define SEED_SLOT  15
#define SEED_MAGIC 0x4E4F54455F534545ULL        /* "NOTE_SEED" */
#define COOKIE_XOR 0x4E4F5445ULL

typedef struct { char *buf; uint32_t size; } Note;

typedef struct {
    uint64_t tag;                    /* +0x00  rol(ses,29) ^ ror(g,37)  明文 */
    uint64_t handler;                /* +0x08  密文，hk_open 后才能用 */
    uint64_t cookie;                 /* +0x10  g_nonce ^ COOKIE_XOR，show 前校验但不打印 */
} Meta;                              /* sizeof == 0x18 */

/* 重叠分配时, 那条笔记(buf = S-0x10, size = 0x30)的元数据会写到 S+0x20;
 * 受保护字段占 [S, S+0x20) —— 所以 META_SZ 必须留得下这 0x20 + sizeof(Meta) */
_Static_assert(sizeof(Meta) + 0x20 <= META_SZ,
               "META_SZ must leave 0x20 tailroom for the overlap note's own meta");

static Note     notes[MAXN];
static uint64_t g_nonce;

#define ROL(x, r) (((x) << (r)) | ((x) >> (64 - (r))))
#define ROR(x, r) (((x) >> (r)) | ((x) << (64 - (r))))

/* tag 的两个方向：反解故意写成"旋转量前缀对消"的等价形式 */
#define TAG(se)    (ROL((se), 29) ^ ROR(g_nonce, 37))
#define UNTAG(t)   (ROR((t), 29) ^ ROR(g_nonce, 2))

/* ------------------------------------------------------------------ */
static uint64_t rnd64(void)
{
    uint64_t v = 0;
    if (getrandom(&v, sizeof v, 0) != (ssize_t)sizeof v)
        exit(1);
    return v;
}

/* handler 的单块变换：函数形态 */
static uint64_t hk_seal(uint64_t cb, uint64_t ses)
{
    return ROL(cb ^ ses, 11) ^ ROR(g_nonce, 23);
}

static uint64_t hk_open(uint64_t v, uint64_t ses)
{
    return ROR(v, 11) ^ ROR(ROR(g_nonce, 23), 11) ^ ses;
}

static void render_default(char *data, size_t len);   /* note_init 要取地址 */

/* 笔记初始化：清零数据区 + 写元数据 */
static void note_init(Note *n, uint64_t ses)
{
    memset(n->buf, 0, n->size);

    Meta *m = (Meta *)(n->buf + n->size);
    m->tag     = TAG(ses);
    m->handler = hk_seal((uint64_t)render_default, ses);
    m->cookie = g_nonce ^ COOKIE_XOR;           /* 守卫: 只校验, 不打印 */
}

/* 默认回调：数据区没加密，直接打印 */
static void render_default(char *data, size_t len)
{
    ssize_t w = 0;
    w += write(1, "data: ", 6);
    w += write(1, data, len);
    w += write(1, "\n", 1);
    (void)w;
}

/* 把会话盐落进笔记内容。放 +0x10 之后: free 只会吃掉前 16 字节的 fd/key。
 * 必须 volatile —— 这两个 store 写完就 free, 编译器会当成死代码直接删掉 */
static void seed_stash(char *b, uint64_t v)
{
    *(volatile uint64_t *)(b + 0x10) = SEED_MAGIC;
    *(volatile uint64_t *)(b + 0x18) = v;
}

/* ------------------------------------------------------------------
 *  启动时的"自清理"：会话盐先落进一条系统笔记，再把这条笔记释放掉。
 *  数据区没被清、指针也没清（UAF）—— 直接 show 那条笔记就能读到残留。
 * ------------------------------------------------------------------ */
static void dadezaizheli(void)
{
    char *b = malloc(SEED_SZ + META_SZ);
    if (!b)
        exit(1);

    notes[SEED_SLOT].buf  = b;
    notes[SEED_SLOT].size = SEED_SZ;
    note_init(&notes[SEED_SLOT], g_nonce);      /* 先把这条笔记初始化干净(会清零) */
    seed_stash(b, g_nonce);                     /* 再把盐写进内容 */

    free(b);                        /* 只用不置空: UAF */
}

/* ---------- 输入 ---------- */
static int rd_line(char *b, size_t cap)
{
    size_t i = 0;
    while (i + 1 < cap) {
        char    c;
        ssize_t r = read(0, &c, 1);
        if (r <= 0) { if (i == 0) return -1; break; }
        if (c == '\n') break;
        b[i++] = c;
    }
    b[i] = '\0';
    return (int)i;
}

static unsigned rd_num(void)
{
    char b[32];
    if (rd_line(b, sizeof b) < 0) exit(0);
    return (unsigned)strtoul(b, NULL, 0);
}

static void rd_data(void *p, size_t n)
{
    size_t got = 0;
    while (got < n) {
        ssize_t r = read(0, (char *)p + got, n - got);
        if (r <= 0) exit(0);
        got += (size_t)r;
    }
}

/* ------------------------------------------------------------------ */
static void add_note(void)
{
    unsigned i;
    size_t   sz;

    printf("which slot do you want to use?\n"); i  = rd_num();
    printf("how long is it?\n");                sz = rd_num();
    if (i >= MAXN || notes[i].buf) return;
    if (sz < MINSZ || sz > MAXSZ || (sz & 0xf)) return;

    char *b = malloc(sz + META_SZ);
    notes[i].buf  = b;
    notes[i].size = (uint32_t)sz;
    note_init(&notes[i], rnd64());
}

static void show_note(void)
{
    unsigned i;

    printf("which note do you want to recall?\n"); i = rd_num();
    if (i >= MAXN || !notes[i].buf) return;

    Meta *m = (Meta *)(notes[i].buf + notes[i].size);
    printf("tag     = %#lx\n", m->tag);
    printf("handler = %#lx\n", m->handler);

    /* 调 handler 前的唯一守卫: cookie 不打印, 玩家得自己算出来 */
    if (m->cookie != (g_nonce ^ COOKIE_XOR)) { puts("note corrupted"); return; }

    void (*h)(char *, size_t) =
        (void (*)(char *, size_t)) hk_open(m->handler, UNTAG(m->tag));
    h(notes[i].buf, notes[i].size);
}

static void edit_note(void)
{
    unsigned i;

    printf("which note do you want to rewrite?\n"); i = rd_num();
    if (i >= MAXN || !notes[i].buf) return;

    printf("content:\n");
    rd_data(notes[i].buf, notes[i].size);      /* 明文，不做任何处理 */
}

static void del_note(void)
{
    unsigned i;

    printf("which note do you want to forget?\n"); i = rd_num();
    if (i >= MAXN || !notes[i].buf) return;

    free(notes[i].buf);                        /* 故意不置空: UAF */
}

int main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    g_nonce = rnd64();
    dadezaizheli();

    puts("Welcome to EnigmaNotes. Every note keeps its own seal.");

    for (;;) {
        puts("1. add\n2. show\n3. edit\n4. del\n5. exit");
        printf("Your choice:\n");
        switch (rd_num()) {
            case 1: add_note();  break;
            case 2: show_note(); break;
            case 3: edit_note(); break;
            case 4: del_note();  break;
            case 5: return 0;
            default: break;
        }
    }
}
