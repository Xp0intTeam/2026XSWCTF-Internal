use std::io::{self, Read};

mod config;

use config::{MASKED_CONST, MASKED_KEY, MASKED_NONCE, MASKED_TARGET, SEED};

const FLAG_LEN: usize = 64;

#[inline(always)]
fn rotl32(value: u32, count: u32) -> u32 {
    (value << count) | (value >> (32 - count))
}

fn load32(bytes: &[u8], offset: usize) -> u32 {
    (bytes[offset] as u32)
        | ((bytes[offset + 1] as u32) << 8)
        | ((bytes[offset + 2] as u32) << 16)
        | ((bytes[offset + 3] as u32) << 24)
}

fn store32(bytes: &mut [u8], offset: usize, value: u32) {
    bytes[offset] = value as u8;
    bytes[offset + 1] = (value >> 8) as u8;
    bytes[offset + 2] = (value >> 16) as u8;
    bytes[offset + 3] = (value >> 24) as u8;
}

#[inline(always)]
fn arx_round(
    state: &mut [u32; 16],
    a: usize,
    b: usize,
    c: usize,
    d: usize,
) {
    state[a] = state[a].wrapping_add(state[b]);
    state[d] = rotl32(state[d] ^ state[a], 5);
    state[c] = state[c].wrapping_add(state[d]);
    state[b] = rotl32(state[b] ^ state[c], 13);
    state[a] = state[a].wrapping_add(state[b]);
    state[d] = rotl32(state[d] ^ state[a], 17);
    state[c] = state[c].wrapping_add(state[d]);
    state[b] = rotl32(state[b] ^ state[c], 9);
}

trait Stage {
    fn expand(&self, seed: &[u8; 64], domain: u8) -> [u8; 64];
}

struct Expand;

impl Stage for Expand {
    #[inline(never)]
    fn expand(&self, seed: &[u8; 64], domain: u8) -> [u8; 64] {
        let mut state = [0u32; 16];
        for i in 0..16 {
            state[i] = load32(seed, i * 4);
        }
        state[0] ^= (domain as u32).wrapping_mul(0x9E37_79B9);
        state[5] ^= (domain as u32).wrapping_mul(0x85EB_CA6B);
        state[10] ^= domain as u32;

        for _ in 0..6 {
            for i in 0..4 {
                arx_round(&mut state, i, i + 4, i + 8, i + 12);
            }
            for i in 0..4 {
                arx_round(
                    &mut state,
                    (i * 3) % 4,
                    (i * 3 + 5) % 16,
                    (i * 3 + 10) % 16,
                    (i * 3 + 15) % 16,
                );
            }
        }

        let mut out = [0u8; 64];
        for i in 0..16 {
            store32(&mut out, i * 4, state[i]);
        }
        out
    }
}

fn derive(seed: &[u8; 64], domain: u8) -> [u8; 64] {
    let stage: &dyn Stage = &Expand;
    stage.expand(seed, domain)
}

#[inline(always)]
fn quarter_round(
    state: &mut [u32; 16],
    a: usize,
    b: usize,
    c: usize,
    d: usize,
) {
    state[a] = state[a].wrapping_add(state[b]);
    state[d] = rotl32(state[d] ^ state[a], 16);
    state[c] = state[c].wrapping_add(state[d]);
    state[b] = rotl32(state[b] ^ state[c], 12);
    state[a] = state[a].wrapping_add(state[b]);
    state[d] = rotl32(state[d] ^ state[a], 8);
    state[c] = state[c].wrapping_add(state[d]);
    state[b] = rotl32(state[b] ^ state[c], 7);
}

struct Block;

impl Block {
    #[inline(never)]
    fn block(
        constant: &[u8; 16],
        key: &[u8; 32],
        nonce: &[u8; 8],
        counter: u64,
    ) -> [u8; 64] {
        let mut state = [0u32; 16];
        for i in 0..4 {
            state[i] = load32(constant, i * 4);
        }
        for i in 0..8 {
            state[4 + i] = load32(key, i * 4);
        }
        state[12] = counter as u32;
        state[13] = (counter >> 32) as u32;
        for i in 0..2 {
            state[14 + i] = load32(nonce, i * 4);
        }

        let mut working = state;
        for _ in 0..10 {
            quarter_round(&mut working, 0, 4, 8, 12);
            quarter_round(&mut working, 1, 5, 9, 13);
            quarter_round(&mut working, 2, 6, 10, 14);
            quarter_round(&mut working, 3, 7, 11, 15);
            quarter_round(&mut working, 0, 5, 10, 15);
            quarter_round(&mut working, 1, 6, 11, 12);
            quarter_round(&mut working, 2, 7, 8, 13);
            quarter_round(&mut working, 3, 4, 9, 14);
        }

        let mut out = [0u8; 64];
        for i in 0..16 {
            store32(&mut out, i * 4, working[i].wrapping_add(state[i]));
        }
        out
    }
}

struct Check;

impl Check {
    #[inline(never)]
    fn check(input: &[u8; FLAG_LEN]) -> bool {
        let pad0 = derive(&SEED, 0);
        let pad1 = derive(&SEED, 1);

        let mut constant = MASKED_CONST;
        for i in 0..16 {
            constant[i] ^= pad0[i];
        }
        let mut key = MASKED_KEY;
        for i in 0..32 {
            key[i] ^= pad0[16 + i];
        }
        let mut nonce = MASKED_NONCE;
        for i in 0..8 {
            nonce[i] ^= pad0[48 + i];
        }
        let mut target = MASKED_TARGET;
        for i in 0..FLAG_LEN {
            target[i] ^= pad1[i] ^ key[i % 32];
        }

        let keystream = Block::block(&constant, &key, &nonce, 0);
        let mut diff = 0u8;
        for i in 0..FLAG_LEN {
            diff |= (input[i] ^ keystream[i]) ^ target[i];
        }
        diff == 0
    }
}

fn main() {
    let mut input = [0u8; FLAG_LEN];
    let stdin = io::stdin();
    if stdin.lock().read_exact(&mut input).is_err() {
        println!("try again");
        return;
    }

    if Check::check(&input) {
        println!("correct");
    } else {
        println!("try again");
    }
}
