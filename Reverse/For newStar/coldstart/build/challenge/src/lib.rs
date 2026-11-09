//! Flag checker compiled to `wasm32-unknown-unknown`.
//!
//! ABI:
//!   input_ptr() -> *mut u8   pointer to a writable input scratch buffer
//!   check(len: usize) -> u32 1 if the buffer contains the flag, else 0
//!
//! The 64-byte candidate is encrypted with AES-256-CBC + PKCS#7 and compared
//! against the sealed 80-byte ciphertext.

use aes::Aes256;
use cbc::cipher::{block_padding::Pkcs7, BlockModeEncrypt, KeyIvInit};
use cbc::Encryptor;
use core::cell::UnsafeCell;
use core::ptr;

const FLAG_LEN: usize = 64;
const CIPHER_LEN: usize = 80;
const MAX_INPUT: usize = 256;

struct InputBuffer(UnsafeCell<[u8; MAX_INPUT]>);

// The module is single-threaded; JS only touches the buffer between calls.
unsafe impl Sync for InputBuffer {}

static INPUT: InputBuffer = InputBuffer(UnsafeCell::new([0; MAX_INPUT]));

#[repr(C, align(16))]
pub struct SecretTable {
    pub marker: [u8; 16],
    pub key: [u8; 32],
    pub iv: [u8; 16],
    pub ciphertext: [u8; CIPHER_LEN],
}

include!("tables.rs");

type Aes256CbcEnc = Encryptor<Aes256>;

#[no_mangle]
pub extern "C" fn input_ptr() -> *mut u8 {
    INPUT.0.get().cast::<u8>()
}

#[no_mangle]
pub extern "C" fn check(len: usize) -> u32 {
    if len != FLAG_LEN {
        return 0;
    }

    // Keep the marker in the module's data section: tools/solve.py uses it to
    // locate the AES key, IV, and sealed ciphertext during the intended solve.
    let marker_ok = unsafe { ptr::read_volatile(ptr::addr_of!(SECRETS.marker[0])) } == b'X';
    if !marker_ok {
        return 0;
    }

    let input = unsafe { core::slice::from_raw_parts(INPUT.0.get().cast::<u8>(), len) };
    let mut buffer = [0u8; CIPHER_LEN];
    buffer[..FLAG_LEN].copy_from_slice(input);

    let encryptor = match Aes256CbcEnc::new_from_slices(&SECRETS.key, &SECRETS.iv) {
        Ok(encryptor) => encryptor,
        Err(_) => return 0,
    };
    let ciphertext = match encryptor.encrypt_padded::<Pkcs7>(&mut buffer, FLAG_LEN) {
        Ok(ciphertext) => ciphertext,
        Err(_) => return 0,
    };
    if ciphertext.len() != CIPHER_LEN {
        return 0;
    }

    let mut difference = 0u8;
    for (&actual, &expected) in ciphertext.iter().zip(SECRETS.ciphertext.iter()) {
        difference |= actual ^ expected;
    }

    (difference == 0) as u32
}

