"""
Silent Bus - intended solution.

Pipeline:
  1. attachments/trace.npz -> decode the clockless one-wire-style bus
     (voltage threshold 1.65 V; low-pulse width encodes the bit:
      < 15 us -> 1, >= 15 us -> 0, > 80 us -> SYNC; MSB first per byte)
  2. per frame: 96 bits = addr_hi + addr_lo + 9 data bytes + checksum
     self-checks that pin the framing:
       - checksum == (addr_hi ^ addr_lo ^ data[0] ^ ... ^ data[8])  (all frames)
       - the 16-bit big-endian addr values are exactly {0, 9, ..., 9*(rows-1)}
         i.e. a complete, duplicate-free set of 9-pixel group start indices
  3. rebuild: out[addr : addr + 9] = data  (the picture travelled the bus in
     a shuffled group order; addr is each group's write-back address), take
     the first W*H pixels, reshape to (H, W), save rebuilt.png, print SHA256

Only needs Python 3 + NumPy + Pillow.
"""

import hashlib
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parent
ATT = BASE / "attachments"

V_THRESHOLD = 1.65   # below this the bus is considered LOW
BIT1_MAX_US = 15     # low pulse shorter than this -> bit 1 (nominal 4 us)
SYNC_MIN_US = 80     # low pulse longer than this  -> SYNC (nominal 100 us)

N_FRAME_BITS = 96    # 16-bit addr + 9 data bytes + 8-bit checksum
N_FRAME_BYTES = 12


def low_runs(voltage: np.ndarray):
    """Start/end sample indices of every maximal LOW run."""
    low = voltage < V_THRESHOLD
    d = np.diff(low.astype(np.int8))
    starts = np.where(d == 1)[0] + 1
    ends = np.where(d == -1)[0] + 1
    if low.size and low[0]:
        starts = np.r_[0, starts]
    if low.size and low[-1]:
        ends = np.r_[ends, low.size]
    return starts, ends


def decode_frames(voltage: np.ndarray, trigger: np.ndarray):
    """Decode (addr16, data[9], checksum) of every frame, in trace order."""
    starts, ends = low_runs(voltage)
    widths = ends - starts
    frames = []
    for i in range(trigger.size):
        trig = int(trigger[i])
        lo = int(np.searchsorted(starts, trig, side="right")) - 1
        if not (starts[lo] <= trig < ends[lo]):
            sys.exit(f"[!] frame {i}: trigger {trig} is not inside a LOW run")
        if widths[lo] <= SYNC_MIN_US:
            sys.exit(f"[!] frame {i}: run at trigger is not a SYNC pulse")
        hi = (int(np.searchsorted(starts, int(trigger[i + 1])))
              if i + 1 < trigger.size else starts.size)
        bw = widths[lo + 1:hi]           # bit pulses of this frame
        if bw.size != N_FRAME_BITS:
            sys.exit(f"[!] frame {i}: expected {N_FRAME_BITS} bit pulses, "
                     f"got {bw.size}")
        bits = (bw < BIT1_MAX_US).astype(np.uint8)   # narrow -> 1, wide -> 0
        vals = []
        for j in range(N_FRAME_BYTES):   # MSB first per byte
            v = 0
            for k in range(8):
                v = (v << 1) | int(bits[j * 8 + k])
            vals.append(v)
        addr = (vals[0] << 8) | vals[1]  # big-endian write-back start index
        frames.append((addr, vals[2:11], vals[11]))
    return frames


def validate_frames(frames):
    """Checksum + addr-coverage self-checks (also pin the field framing)."""
    bad = 0
    for fi, (addr, data, csum) in enumerate(frames):
        exp = (addr >> 8) ^ (addr & 0xFF)
        for b in data:
            exp ^= b
        if csum != exp:
            bad += 1
            if bad <= 3:
                print(f"[!] frame {fi}: checksum={csum:#04x} "
                      f"(want {exp:#04x})")
    if bad:
        return False
    addrs = sorted(a for a, _, _ in frames)
    if addrs != list(range(0, len(frames) * 9, 9)):
        print("[!] addr values are not a duplicate-free set of "
              "9-pixel group starts")
        return False
    return True


def rebuild_image(frames, w: int, h: int) -> np.ndarray:
    """Write every frame's 9 bytes back to its addr; trim; reshape."""
    out = np.zeros(len(frames) * 9, dtype=np.uint8)
    for addr, data, _ in frames:
        out[addr:addr + 9] = np.array(data, dtype=np.uint8)
    return out[: w * h].reshape(h, w)


def read_size_from_challenge_md():
    md = BASE / "challenge.md"
    if not md.is_file():
        sys.exit("[!] challenge.md not found next to solve.py")
    m = re.search(r"重建图像尺寸[：:]\s*(\d+)\s*[×xX]\s*(\d+)",
                  md.read_text(encoding="utf-8"))
    if not m:
        sys.exit("[!] '重建图像尺寸：W×H' line not found in challenge.md")
    return int(m.group(1)), int(m.group(2))


def main() -> None:
    tr = np.load(ATT / "trace.npz")
    voltage = tr["voltage"].astype(np.float32)
    trigger = tr["trigger"].astype(np.int64)

    frames = decode_frames(voltage, trigger)
    print(f"[+] decoded {len(frames)} frames x {N_FRAME_BITS} bits")
    if not validate_frames(frames):
        sys.exit("[!] checksum / addr validation failed - decode is wrong")
    print("[+] all checksums check out; addr values cover every "
          "9-pixel group exactly once")

    w, h = read_size_from_challenge_md()
    print(f"[+] rebuild size from challenge.md: {w}x{h}")
    img = rebuild_image(frames, w, h)

    out = BASE / "rebuilt.png"
    Image.fromarray(img, "L").save(out)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    print(f"[+] saved {out.name} ({w}x{h})")
    print(f"[+] SHA256(rebuilt.png) = {digest}")


if __name__ == "__main__":
    main()
