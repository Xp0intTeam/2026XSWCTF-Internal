// build: gcc -Wl,-z,lazy -o chall chall.c   (PIE+NX+canary+Partial RELRO; add -s to strip)

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/mman.h>

static char *g_pad;
static unsigned int g_len;

static void setup(void) {
    alarm(60);
    setvbuf(stdin, 0, 2, 0);
    setvbuf(stdout, 0, 2, 0);
    setvbuf(stderr, 0, 2, 0);
    g_pad = mmap(0, 0x2000, PROT_READ | PROT_WRITE,
                 MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (g_pad == MAP_FAILED) _exit(-2);
    memset(g_pad, 0, 0x2000);
}

static int read_line(char *buf, unsigned int n) {
    unsigned int i = 0;
    while (i < n) {
        read(0, buf + i, 1);
        if (buf[i] == '\n') { buf[i] = 0; return i; }
        i++;
    }
    return i;
}

static void append(void) {                    /* choice 1 */
    unsigned int n;
    if (g_len > 0x1fff) { puts("pad full"); return; }
    printf("line: ");
    n = read_line(g_pad + g_len, 0x2000 - g_len);
    if (n > 0) puts("appended");
    g_len += n;
}

static void show(void) {                      /* choice 2 */
    puts("---- pad ----");
    puts(g_pad);
    puts("-------------");
}

static void wipe(void) {                      /* choice 3 */
    memset(g_pad, 0, 0x2000);
    g_len = 0;
}

static int off_ok(unsigned int off) {
    return (off >= 8 && off <= 0xffffffe);
}

static void peek(void) {                      /* choice 4 */
    unsigned int off;
    printf("offset: ");
    if (scanf("%u", &off) != 1) { puts("bad offset"); _exit(1); }
    if (!off_ok(off)) { puts("bad offset"); return; }
    printf("bytes: ");
    write(1, g_pad + off, 6);
    printf("\n");
}

static void poke(void) {                      /* choice 5: the bug */
    unsigned int off;
    char note[0x20];
    printf("offset: ");
    if (scanf("%u", &off) != 1) { puts("bad offset"); _exit(1); }
    if (!off_ok(off)) { puts("bad offset"); return; }
    printf("note: ");
    read_line(note, 0x60);                    /* overflow: 0x60 -> 0x20 buf */
    strncpy(g_pad + off, note, 6);            /* 6-byte poke */
}

int main(void) {
    int choice;
    setup();
    puts("== bytepad ==");
    while (1) {
        puts("1) append  2) show  3) wipe  4) peek  5) poke  6) quit");
        printf("choice: ");
        if (scanf("%u", &choice) != 1) break;
        switch (choice) {
        case 1: append(); break;
        case 2: show();   break;
        case 3: wipe();   break;
        case 4: peek();   break;
        case 5: poke();   break;
        case 6: _exit(0);
        default: break;
        }
    }
    _exit(0);                                 /* the only exits are _exit */
    return 0;
}
