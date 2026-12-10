import Data.Word (Word8, Word64)
import Numeric (readHex)
import Data.ByteString.Internal (unpackBytes)
import Data.ByteString.Char8 (pack)
import Control.Exception (evaluate)
import System.CPUTime (getCPUTime)
import System.Exit (exitWith, ExitCode(ExitFailure, ExitSuccess))
import System.IO (hFlush, stdout)
import Generated (seedHex, ciphertext, mix64, checkBlocks)

-- SplitMix64: the XOR keystream is derived from a 64-bit seed
gamma :: Word64
gamma = 0x9e3779b97f4a7c15

seed :: Word64
seed = fromIntegral (fst (readHex seedHex !! 0))

-- keystream is generated directly for the whole ciphertext, no cycle
keystream :: [Word8]
keystream = take (length ciphertext) (map (fromIntegral . mix64) (iterate (+ gamma) (seed + gamma)))

stringToBytes :: String -> [Word8]
stringToBytes = unpackBytes . pack

-- checkBlocks is a bijective block check: pack8(enc) and pack8(ct) are mixed
-- with the SplitMix64 bijection and compared/accumulated, so it accepts exactly
-- one input. No per-byte keystream/ciphertext pair is kept side by side.
check :: [Int] -> [Word8] -> IO ()
check padding input = do
    let kept = length padding
    kept `seq`
        if checkBlocks keystream input ciphertext == 0
            then putStrLn "Correct" >> exitWith ExitSuccess
            else putStrLn "Wrong" >> exitWith (ExitFailure 1)

main :: IO ()
main = do
    -- per-run heap-layout perturbation: hold a CPU-time-sized padding list
    t <- getCPUTime
    let padLen = fromIntegral (t `mod` 65536)
        padding = [1 .. padLen] :: [Int]
    _ <- evaluate (sum padding)
    putStr "Enter flag: "
    hFlush stdout
    input <- getLine
    let inputBytes = stringToBytes input
    if length inputBytes /= length ciphertext
        then putStrLn "Wrong" >> exitWith (ExitFailure 1)
        else check padding inputBytes
