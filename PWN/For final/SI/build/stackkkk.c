#define _GNU_SOURCE
#include <stdio.h>
#include <unistd.h>
#include <stddef.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <linux/audit.h>
#include <linux/seccomp.h>
#include <linux/filter.h>

#ifndef __NR_execveat
#define __NR_execveat 322
#endif
#ifndef SECCOMP_RET_KILL_PROCESS
#define SECCOMP_RET_KILL_PROCESS SECCOMP_RET_KILL
#endif

__asm__(
    ".text\n\t"
    ".globl g_pop_rdi\n\t"
    "g_pop_rdi:\n\t"
    "pop %rdi\n\t"
    "ret\n\t"
    ".globl g_pop_rdx\n\t"
    "g_pop_rdx:\n\t"
    "pop %rdx\n\t"
    "ret\n\t"
);

static struct {
    char stack_pad[0x800];
    char stage[0x48];
    char chain[0x200];
    char flagbuf[0x100];
} G __attribute__((aligned(16)));

static struct sock_filter seccomp_filter[] = {
    BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, arch)),
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, AUDIT_ARCH_X86_64, 1, 0),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
    BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
    BPF_JUMP(BPF_JMP | BPF_JGE | BPF_K, 0x40000000U, 0, 1),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_execve, 0, 1),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_execveat, 0, 1),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),
    BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
};
static struct sock_fprog seccomp_prog = {
    .len = (unsigned short)(sizeof(seccomp_filter) / sizeof(seccomp_filter[0])),
    .filter = seccomp_filter,
};

static void sandbox(void) {
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0) _exit(1);
    if (prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &seccomp_prog) != 0) _exit(1);
}

__attribute__((noinline))
static void vuln(void) {
    char buf[0x10];
    puts("RIP : RSP... don't leave me behind... not after all the push and pop we've been through!");
    puts("RBP : I was here first! I built this stack frame for you before he ever showed up!");
    read(0, buf, 0x20);
}

int main(void) {
    static int inited;
    volatile char pad[0x40];
    pad[0] = 0;

    if (!inited) {
        inited = 1;
        setvbuf(stdout, NULL, _IONBF, 0);
        sandbox();
        puts("welcome");
    }

    read(0, G.stage, sizeof(G.stage));
    puts(G.stage);
    vuln();
    return 0;
}
