use std::io::{self, Write};

// ============================================================
//  Bytecode XOR key — each byte of BYTECODE is XOR'd with this
// ============================================================
const XK: u8 = 0xA3;

// ============================================================
//  Anti-LLM Layer 1: Opaque predicates
// ============================================================
#[inline(never)]
fn opaque_true() -> bool {
    let a: u64 = 0xDEAD_BEEF_1337_C0DE;
    let b: u64 = 0xCAFE_BABE_F00D_FACE;
    let c = a.wrapping_mul(b);
    let d = c ^ 0xFFFF_FFFF_FFFF_FFFF;
    let e = d.wrapping_add(1);
    (e & 1) == (e & 1)
}

#[inline(never)]
fn junk_mix(x: u32) -> u32 {
    let mut y = x;
    y = y.wrapping_mul(0xCC9E_2D51);
    y = (y << 15) | (y >> 17);
    y ^= 0x1B87_3381;
    y
}

// ============================================================
//  VM State
// ============================================================
struct Vm {
    stack: Vec<u32>,
    ip: usize,
    input: Vec<u8>,
    inp_pos: usize,
    done: Option<bool>,
    sbox: [u8; 256],
    rc4_i: u8,
    rc4_j: u8,
    _pad: [u64; 2],
}

// ============================================================
//  Opcode handler type — function pointer dispatch
//  Anti-LLM: LLMs can't statically resolve indirect calls
// ============================================================
type Handler = fn(&mut Vm, &[u8]);

fn h_nop(_vm: &mut Vm, _code: &[u8]) {
    let _ = junk_mix(0);
}

fn h_push(vm: &mut Vm, code: &[u8]) {
    let v = code[vm.ip] as u32;
    vm.ip += 1;
    vm.stack.push(v);
    let _ = junk_mix(v);
}

fn h_xor(vm: &mut Vm, _code: &[u8]) {
    let b = vm.stack.pop().unwrap_or(0);
    let a = vm.stack.pop().unwrap_or(0);
    let r = a ^ b;
    vm.stack.push(r);
    let _ = junk_mix(r);
}

fn h_cmp(vm: &mut Vm, _code: &[u8]) {
    let b = vm.stack.pop().unwrap_or(0);
    let a = vm.stack.pop().unwrap_or(0);
    vm.stack.push(if a == b { 1 } else { 0 });
}

fn h_jz(vm: &mut Vm, code: &[u8]) {
    let lo = code[vm.ip] as u16;
    let hi = code[vm.ip + 1] as u16;
    let offset = (lo | (hi << 8)) as i16;
    vm.ip += 2;
    if vm.stack.pop().unwrap_or(0) == 0 {
        vm.ip = ((vm.ip as isize) + offset as isize) as usize;
    }
}

fn h_load(vm: &mut Vm, _code: &[u8]) {
    let b = if vm.inp_pos < vm.input.len() {
        vm.input[vm.inp_pos]
    } else {
        0
    };
    vm.inp_pos += 1;
    vm.stack.push(b as u32);
}

fn h_ok(vm: &mut Vm, _code: &[u8]) {
    vm.done = Some(true);
}

fn h_fail(vm: &mut Vm, _code: &[u8]) {
    vm.done = Some(false);
}

fn h_swap(vm: &mut Vm, _code: &[u8]) {
    let n = vm.stack.len();
    if n >= 2 {
        vm.stack.swap(n - 1, n - 2);
    }
}

fn h_rc4_init(vm: &mut Vm, _code: &[u8]) {
    let key_len = vm.stack.pop().unwrap_or(0) as usize;
    let mut key = Vec::with_capacity(key_len);
    for _ in 0..key_len {
        key.push(vm.stack.pop().unwrap_or(0) as u8);
    }
    key.reverse();
    // KSA
    for i in 0..256 {
        vm.sbox[i] = i as u8;
    }
    let mut j: u8 = 0;
    for i in 0..256u16 {
        let iu = i as u8;
        j = j.wrapping_add(vm.sbox[iu as usize]).wrapping_add(key[(i as usize) % key_len]);
        vm.sbox.swap(iu as usize, j as usize);
    }
    vm.rc4_i = 0;
    vm.rc4_j = 0;
    let _ = junk_mix(key_len as u32);
}

fn h_rc4_xor(vm: &mut Vm, _code: &[u8]) {
    // PRGA step
    vm.rc4_i = vm.rc4_i.wrapping_add(1);
    vm.rc4_j = vm.rc4_j.wrapping_add(vm.sbox[vm.rc4_i as usize]);
    vm.sbox.swap(vm.rc4_i as usize, vm.rc4_j as usize);
    let t = vm.sbox[vm.rc4_i as usize].wrapping_add(vm.sbox[vm.rc4_j as usize]);
    let ks = vm.sbox[t as usize];
    // XOR input byte with keystream
    let b = vm.stack.pop().unwrap_or(0) as u8;
    vm.stack.push((b ^ ks) as u32);
}

// ============================================================
//  Handler dispatch table (14 entries)
//    0=nop  1=push  2=xor   3=cmp  4=jz(i16)  5=nop
//    6=load 7=ok    8=fail  9=swap 10=nop     11=nop
//    12=rc4_init  13=rc4_xor
// ============================================================
static HANDLERS: [Handler; 14] = [
    h_nop, h_push, h_xor, h_cmp, h_jz, h_nop, h_load, h_ok, h_fail, h_swap,
    h_nop, h_nop, h_rc4_init, h_rc4_xor,
];

impl Vm {
    fn new(input: &[u8]) -> Self {
        Vm {
            stack: Vec::with_capacity(64),
            ip: 0,
            input: input.to_vec(),
            inp_pos: 0,
            done: None,
            sbox: [0u8; 256],
            rc4_i: 0,
            rc4_j: 0,
            _pad: [0; 2],
        }
    }

    fn run(&mut self, encoded: &[u8]) -> bool {
        // XOR-decode bytecode at runtime
        let code: Vec<u8> = encoded.iter().map(|b| b ^ XK).collect();

        loop {
            if self.ip >= code.len() {
                return false;
            }

            let op_idx = code[self.ip] as usize;
            self.ip += 1;

            // Anti-LLM Layer 2: dummy branch on opaque predicate
            if opaque_true() {
                let _ = junk_mix(self.ip as u32);
            } else {
                unsafe { std::hint::unreachable_unchecked() }
            }

            if op_idx < HANDLERS.len() {
                HANDLERS[op_idx](self, &code);
            }

            if let Some(result) = self.done {
                return result;
            }
        }
    }
}

// ============================================================
//  XOR-encoded bytecode  (205 bytes)
//
//  Flag: XSWCTF{rc4_vmp_s0_fun}  (22 chars)
//  Algorithm: RC4 stream cipher, key = "xsw_key_2026"
//
//  Init (27 bytes):
//    PUSH key[0..11], PUSH key_len, RC4_INIT
//
//  Per char (8 bytes):
//    LOAD RC4_XOR PUSH(exp) CMP JZ(lo,hi)
//
//  All bytes XOR'd with 0xA3.
// ============================================================
static BYTECODE: &[u8] = &[
    // RC4 init: key="xsw_key_2026" (key bytes first, key_len last)
    0xA2, 0xDB, 0xA2, 0xD0, 0xA2, 0xD4, 0xA2, 0xFC, 0xA2, 0xC8, 0xA2, 0xC6, 0xA2, 0xDA, 0xA2, 0xFC, 0xA2, 0x91, 0xA2, 0x93, 0xA2, 0x91, 0xA2, 0x95, 0xA2, 0xAF, 0xAF,
    // char 0: 'X', jz +169
    0xA5, 0xAE, 0xA2, 0xCD, 0xA0, 0xA7, 0x0A, 0xA3,
    // char 1: 'S', jz +161
    0xA5, 0xAE, 0xA2, 0xF0, 0xA0, 0xA7, 0x02, 0xA3,
    // char 2: 'W', jz +153
    0xA5, 0xAE, 0xA2, 0x4C, 0xA0, 0xA7, 0x3A, 0xA3,
    // char 3: 'C', jz +145
    0xA5, 0xAE, 0xA2, 0x15, 0xA0, 0xA7, 0x32, 0xA3,
    // char 4: 'T', jz +137
    0xA5, 0xAE, 0xA2, 0x5D, 0xA0, 0xA7, 0x2A, 0xA3,
    // char 5: 'F', jz +129
    0xA5, 0xAE, 0xA2, 0x72, 0xA0, 0xA7, 0x22, 0xA3,
    // char 6: '{', jz +121
    0xA5, 0xAE, 0xA2, 0x57, 0xA0, 0xA7, 0xDA, 0xA3,
    // char 7: 'r', jz +113
    0xA5, 0xAE, 0xA2, 0x4F, 0xA0, 0xA7, 0xD2, 0xA3,
    // char 8: 'c', jz +105
    0xA5, 0xAE, 0xA2, 0x9F, 0xA0, 0xA7, 0xCA, 0xA3,
    // char 9: '4', jz +97
    0xA5, 0xAE, 0xA2, 0xC2, 0xA0, 0xA7, 0xC2, 0xA3,
    // char 10: '_', jz +89
    0xA5, 0xAE, 0xA2, 0x62, 0xA0, 0xA7, 0xFA, 0xA3,
    // char 11: 'v', jz +81
    0xA5, 0xAE, 0xA2, 0x77, 0xA0, 0xA7, 0xF2, 0xA3,
    // char 12: 'm', jz +73
    0xA5, 0xAE, 0xA2, 0xD7, 0xA0, 0xA7, 0xEA, 0xA3,
    // char 13: 'p', jz +65
    0xA5, 0xAE, 0xA2, 0xCE, 0xA0, 0xA7, 0xE2, 0xA3,
    // char 14: '_', jz +57
    0xA5, 0xAE, 0xA2, 0xCF, 0xA0, 0xA7, 0x9A, 0xA3,
    // char 15: 's', jz +49
    0xA5, 0xAE, 0xA2, 0x96, 0xA0, 0xA7, 0x92, 0xA3,
    // char 16: '0', jz +41
    0xA5, 0xAE, 0xA2, 0x2E, 0xA0, 0xA7, 0x8A, 0xA3,
    // char 17: '_', jz +33
    0xA5, 0xAE, 0xA2, 0xA7, 0xA0, 0xA7, 0x82, 0xA3,
    // char 18: 'f', jz +25
    0xA5, 0xAE, 0xA2, 0x32, 0xA0, 0xA7, 0xBA, 0xA3,
    // char 19: 'u', jz +17
    0xA5, 0xAE, 0xA2, 0xB9, 0xA0, 0xA7, 0xB2, 0xA3,
    // char 20: 'n', jz +9
    0xA5, 0xAE, 0xA2, 0xFB, 0xA0, 0xA7, 0xAA, 0xA3,
    // char 21: '}', jz +1
    0xA5, 0xAE, 0xA2, 0xE2, 0xA0, 0xA7, 0xA2, 0xA3,
    // HALT_OK
    0xA4,
    // HALT_FAIL
    0xAB,
];

// ============================================================
//  Entry point
// ============================================================
fn main() {
    let mut input = String::new();
    print!("flag: ");
    let _ = io::stdout().flush();
    io::stdin().read_line(&mut input).unwrap();
    let input = input.trim();

    // Anti-LLM Layer 3: run VM through a thunk to hide direct call
    let result = run_check(input.as_bytes());
    if result {
        println!("correct!");
    } else {
        println!("wrong!");
    }
}

#[inline(never)]
fn run_check(input: &[u8]) -> bool {
    let mut vm = Vm::new(input);
    vm.run(BYTECODE)
}