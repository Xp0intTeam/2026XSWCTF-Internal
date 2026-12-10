#define _GNU_SOURCE
#include <sys/mman.h>

#ifndef MAP_FIXED_NOREPLACE
#define MAP_FIXED_NOREPLACE 0x100000
#endif

/*
 * The GHC RTS maps its heap with a fixed hint of 0x4200000000 when that
 * address is free. Reserve the range in an ELF constructor (runs before the
 * RTS starts) so the kernel has to place the heap elsewhere, i.e. under ASLR.
 * PROT_NONE means this costs no physical memory. If the address is already
 * taken or the syscall fails, we simply fall back to the default behaviour.
 */
__attribute__((constructor))
static void displace_ghc_heap_base(void) {
    (void) mmap((void *)0x4200000000ULL, 0x40000000ULL, PROT_NONE,
                MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
}
