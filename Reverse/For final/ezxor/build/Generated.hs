module Generated (seedHex, ciphertext, mix64, checkBlocks) where

import Data.Bits (xor, shiftR, shiftL, (.|.))
import Data.Word (Word8, Word64)

seedHex :: String
seedHex = "e052b0aca2df0fa8"

ciphertext :: [Word8]
ciphertext = [0x49, 0xee, 0xf7, 0x1b, 0x23, 0x1d, 0xfc, 0xfc, 0x26, 0xce, 0xb3, 0x3a, 0xd7, 0x9d, 0x0c, 0x57, 0x7f, 0x7c, 0xed, 0x7f, 0xd7, 0x27, 0x00, 0xa3, 0x78, 0x60, 0xd2, 0x38, 0xbc, 0x5e, 0x88, 0x84]

mix64 :: Word64 -> Word64
mix64 z0 =
    let z1 = (z0 `xor` (z0 `shiftR` 30)) * 0xbf58476d1ce4e5b9
        z2 = (z1 `xor` (z1 `shiftR` 27)) * 0x94d049bb133111eb
    in z2 `xor` (z2 `shiftR` 31)

-- bijective block check: pack8 (input xor keystream) and the
-- ciphertext block, then mix both; equality is preserved exactly.
checkBlocks :: [Word8] -> [Word8] -> [Word8] -> Word64
checkBlocks (k0:k1:k2:k3:k4:k5:k6:k7:k8:k9:k10:k11:k12:k13:k14:k15:k16:k17:k18:k19:k20:k21:k22:k23:k24:k25:k26:k27:k28:k29:k30:k31:_)
            (x0:x1:x2:x3:x4:x5:x6:x7:x8:x9:x10:x11:x12:x13:x14:x15:x16:x17:x18:x19:x20:x21:x22:x23:x24:x25:x26:x27:x28:x29:x30:x31:_)
            (c0:c1:c2:c3:c4:c5:c6:c7:c8:c9:c10:c11:c12:c13:c14:c15:c16:c17:c18:c19:c20:c21:c22:c23:c24:c25:c26:c27:c28:c29:c30:c31:_) =
    let e0 = fromIntegral (x0 `xor` k0) .|. (fromIntegral (x1 `xor` k1) `shiftL` 8) .|. (fromIntegral (x2 `xor` k2) `shiftL` 16) .|. (fromIntegral (x3 `xor` k3) `shiftL` 24) .|. (fromIntegral (x4 `xor` k4) `shiftL` 32) .|. (fromIntegral (x5 `xor` k5) `shiftL` 40) .|. (fromIntegral (x6 `xor` k6) `shiftL` 48) .|. (fromIntegral (x7 `xor` k7) `shiftL` 56)
        t0 = fromIntegral c0 .|. (fromIntegral c1 `shiftL` 8) .|. (fromIntegral c2 `shiftL` 16) .|. (fromIntegral c3 `shiftL` 24) .|. (fromIntegral c4 `shiftL` 32) .|. (fromIntegral c5 `shiftL` 40) .|. (fromIntegral c6 `shiftL` 48) .|. (fromIntegral c7 `shiftL` 56)
        d0 = mix64 e0 `xor` mix64 t0
        e1 = fromIntegral (x8 `xor` k8) .|. (fromIntegral (x9 `xor` k9) `shiftL` 8) .|. (fromIntegral (x10 `xor` k10) `shiftL` 16) .|. (fromIntegral (x11 `xor` k11) `shiftL` 24) .|. (fromIntegral (x12 `xor` k12) `shiftL` 32) .|. (fromIntegral (x13 `xor` k13) `shiftL` 40) .|. (fromIntegral (x14 `xor` k14) `shiftL` 48) .|. (fromIntegral (x15 `xor` k15) `shiftL` 56)
        t1 = fromIntegral c8 .|. (fromIntegral c9 `shiftL` 8) .|. (fromIntegral c10 `shiftL` 16) .|. (fromIntegral c11 `shiftL` 24) .|. (fromIntegral c12 `shiftL` 32) .|. (fromIntegral c13 `shiftL` 40) .|. (fromIntegral c14 `shiftL` 48) .|. (fromIntegral c15 `shiftL` 56)
        d1 = mix64 e1 `xor` mix64 t1
        e2 = fromIntegral (x16 `xor` k16) .|. (fromIntegral (x17 `xor` k17) `shiftL` 8) .|. (fromIntegral (x18 `xor` k18) `shiftL` 16) .|. (fromIntegral (x19 `xor` k19) `shiftL` 24) .|. (fromIntegral (x20 `xor` k20) `shiftL` 32) .|. (fromIntegral (x21 `xor` k21) `shiftL` 40) .|. (fromIntegral (x22 `xor` k22) `shiftL` 48) .|. (fromIntegral (x23 `xor` k23) `shiftL` 56)
        t2 = fromIntegral c16 .|. (fromIntegral c17 `shiftL` 8) .|. (fromIntegral c18 `shiftL` 16) .|. (fromIntegral c19 `shiftL` 24) .|. (fromIntegral c20 `shiftL` 32) .|. (fromIntegral c21 `shiftL` 40) .|. (fromIntegral c22 `shiftL` 48) .|. (fromIntegral c23 `shiftL` 56)
        d2 = mix64 e2 `xor` mix64 t2
        e3 = fromIntegral (x24 `xor` k24) .|. (fromIntegral (x25 `xor` k25) `shiftL` 8) .|. (fromIntegral (x26 `xor` k26) `shiftL` 16) .|. (fromIntegral (x27 `xor` k27) `shiftL` 24) .|. (fromIntegral (x28 `xor` k28) `shiftL` 32) .|. (fromIntegral (x29 `xor` k29) `shiftL` 40) .|. (fromIntegral (x30 `xor` k30) `shiftL` 48) .|. (fromIntegral (x31 `xor` k31) `shiftL` 56)
        t3 = fromIntegral c24 .|. (fromIntegral c25 `shiftL` 8) .|. (fromIntegral c26 `shiftL` 16) .|. (fromIntegral c27 `shiftL` 24) .|. (fromIntegral c28 `shiftL` 32) .|. (fromIntegral c29 `shiftL` 40) .|. (fromIntegral c30 `shiftL` 48) .|. (fromIntegral c31 `shiftL` 56)
        d3 = mix64 e3 `xor` mix64 t3
    in d0 .|. d1 .|. d2 .|. d3
checkBlocks _ _ _ = 1
