    .intel_syntax noprefix

#include "config.h"

    .section .rodata
    .type msg_prompt, @object
msg_prompt:
    .asciz "flag: "
    .type msg_correct, @object
msg_correct:
    .asciz "correct\n"
    .type msg_try, @object
msg_try:
    .asciz "try again\n"

    .section .bss
    .type input, @object
input:
    .space 1
    .type wrong, @object
wrong:
    .space 1

    .text

    .type g_pop_rax, @function
g_pop_rax:
    pop rax
    ret
    .type g_pop_rdi, @function
g_pop_rdi:
    pop rdi
    ret
    .type g_pop_rsi, @function
g_pop_rsi:
    pop rsi
    ret
    .type g_pop_rdx, @function
g_pop_rdx:
    pop rdx
    ret
    .type g_pop_r8, @function
g_pop_r8:
    pop r8
    ret
    .type g_pop_r9, @function
g_pop_r9:
    pop r9
    ret
    .type g_pop_r10, @function
g_pop_r10:
    pop r10
    ret
    .type g_pop_r11, @function
g_pop_r11:
    pop r11
    ret

    .type g_pop_rcx, @function
g_pop_rcx:
    pop rcx
    ret

    .type g_zero_eax, @function
g_zero_eax:
    xor eax, eax
    ret

    .type g_syscall, @function
g_syscall:
    syscall
    ret

    .type g_xor_al_rsi, @function
g_xor_al_rsi:
    xor al, byte ptr [rsi]
    ret

    .type g_xor_al_cl, @function
g_xor_al_cl:
    xor al, cl
    ret

    .type g_or_r8_al, @function
g_or_r8_al:
    or byte ptr [r8], al
    ret

    .type g_cmp_r10_0, @function
g_cmp_r10_0:
    cmp byte ptr [r10], 0
    ret

    .type g_cmovne_rsi_r8, @function
g_cmovne_rsi_r8:
    cmovne rsi, r8
    ret

    .type g_cmovne_edx_r9d, @function
g_cmovne_edx_r9d:
    cmovne edx, r9d
    ret

    .type g_cmove_edi_r11d, @function
g_cmove_edi_r11d:
    cmove edi, r11d
    ret

    .globl _start
    .type _start, @function
_start:
    push offset g_syscall
    push 60
    push offset g_pop_rax
    push offset g_cmove_edi_r11d
    push offset g_cmp_r10_0
    push 1
    push offset g_pop_rdi
    push 0
    push offset g_pop_r11
    push offset g_syscall
    push 1
    push offset g_pop_rax
    push offset g_cmovne_edx_r9d
    push offset g_cmovne_rsi_r8
    push offset g_cmp_r10_0
    push 10
    push offset g_pop_r9
    push offset msg_try
    push offset g_pop_r8
    push 8
    push offset g_pop_rdx
    push offset msg_correct
    push offset g_pop_rsi
    push 1
    push offset g_pop_rdi
    push offset wrong
    push offset g_pop_r10

#include "chain_data.inc"

    push offset wrong
    push offset g_pop_r8
    push 1
    push offset g_pop_rdx
    push offset input
    push offset g_pop_rsi
    push 0
    push offset g_pop_rdi
    push offset g_syscall
    push 6
    push offset g_pop_rdx
    push offset msg_prompt
    push offset g_pop_rsi
    push 1
    push offset g_pop_rdi
    push 1
    push offset g_pop_rax

    ret

    .section .note.GNU-stack,"",@progbits
