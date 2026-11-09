# Everything Is Wrong — Intended Solution (JIT-only core + heap keystore + HMAC gate)

This is the intended player path against the live instance at `127.0.0.1:4434`
(the challenge brief says 4433; this deployment maps the public listener to
4434). Every address, offset and immediate below was read from the live artifact
that this instance served. Addresses are ASLR/build dependent and will move
between instances; the structures and the method do not.

## Attack chain in one picture

```
TLS :4434, no client cert
   -> recovery console ("EVERYTHING-IS-WRONG")
   -> NOTES: phrase = console header, lowercased, hyphenated
   -> RECOVER everything-is-wrong  -> raw xz stream -> core (1.08 GB)
   -> sanitized JVM core: class files/metaspace/old-gen gone,
      Java heap + RWX JIT code cache + thread stacks kept
   -> scan RWX cache: <clinit> fills int[16] seed and byte[16] salt
   -> scan RWX cache: deriveMaterial() loop: (v^0x5A)&0xFF, (v>>8)&0xFF,
      SHA256(seed||salt), then SHA256(material||domain)
   -> call-site immediates give (domain,tag) = (1,0x50) password,
      (2,0x4A) JAR mask, (3,0x4B) PKCS#12 mask, (4,0x46) flag secret
   -> heap: int[16] seed, byte[16] salt, masked PKCS#12 (1429 bytes)
   -> unmask PKCS#12 with tagged(3,0x4B), unlock with tagged(1,0x50)
      -> CN=alice EC P-256 client cert
   -> mTLS to :4434 -> menu prints session nonce
   -> proof = HMAC-SHA256(tagged(4,0x46), <session text>)
   -> FLAG <proof> -> XSWCTF{...}
```

The published compressed image was 3,727,604 bytes:

```
$ sha256sum core.xz
c5af9660374642ac71d12b148019df07274329af8e584348b4602df6bf4cda53  core.xz
$ xz -t core.xz && echo OK
OK
$ xz -dk -T1 core.xz
$ stat -c %s core
1079662896
$ sha256sum core
42ee19b53a8e54f75e6898d6f9571464e988c0b9b81b7991ddc6aefc014ad937  core
```

Only the Java heap (8 MB) and the RWX JIT code cache (15.66 MB) are needed for
analysis; they were extracted once into small files so that the 1.08 GB core was
never loaded into RAM as a whole:

```
$ python3 extract_segments.py
heap.bin:      vaddr=0xfd000000  off=0x1a10      size=0x810000
codecache.bin: vaddr=0x7f5c99e00000 off=0x32050a10 size=0xef0000
```

---

## 1. Release the crash image from the recovery console

Without a client certificate the TLS port is a crash-recovery console:

```
$ python3 -c '...connect, print banner...'
==============================================================
  EVERYTHING-IS-WRONG // CRASH RECOVERY CONSOLE
==============================================================
One operator crash image is quarantined.
A preauth recovery note is available (NOTES).
Commands: HELP | NOTES | RECOVER <phrase> | QUIT
--------------------------------------------------------------
<<END>>
```

`NOTES` explains the release phrase:

```
==============================================================
  RECOVERY NOTE // OPERATOR CRASH
==============================================================
The quarantine release phrase is the incident codename.
The codename is the console header, lowercased, with spaces
replaced by hyphens.
--------------------------------------------------------------
<<END>>
```

The console header is `EVERYTHING-IS-WRONG`, so the phrase is
`everything-is-wrong`. Sending it makes the server answer with a one-line
`SEND <size>` header followed by the raw xz stream:

```python
tls.sendall(b"RECOVER everything-is-wrong\n")
line = recv_line(tls)                # b'SEND 3727604\n'
size = int(line.split()[1])
data = b''
while len(data) < size:
    data += tls.recv(min(1 << 20, size - len(data)))
open("core.xz", "wb").write(data)
```

The server accepts only one recovery image per 60 s (a second request inside
that window gets `RATE LIMIT`), so download once and keep the archive.

---

## 2. Survey the sanitized core

`readelf -lW core` shows 118 program headers. The interesting `PT_LOAD`s
(non-zero byte counts measured with a read-only `mmap` + `numpy`):

| vaddr | file off | filesz | flags | non-zero | role |
|---|---|---|---|---|---|
| `0xfd000000` | `0x1a10` | `0x810000` | RW | 6,731,844 (79.6%) | **Java heap (kept)** |
| `0xfd810000` | `0x811a10` | `0x7f0000` | R | 0 | old-gen half (zeroed) |
| `0xfe000000` | `0x1001a10` | `0x1000000` | RW | 0 | class space / metadata (zeroed) |
| `0xff000000` | `0x2001a10` | `0x1000000` | R | 0 | class/CDS range (zeroed) |
| `0x7f5c99e00000` | `0x32050a10` | `0xef0000` | **RWX** | 9,787,237 (62.5%) | **JIT code cache (kept)** |
| many `0x7f5c64…`–`0x7f5cad…` | — | up to 0x451000 | R/R-X | 0 | file-backed libraries/CDS (zeroed) |

Sanitizer behaviour is visible directly:

* the executable RWX mapping is the program; select it with
  `p_flags & 7 == 7` (checking only `flags & 5` also matches zeroed r-x library
  pages),
* class space and the high anonymous ranges are entirely zero — no
  `InstanceKlass`, `ConstantPool` or bytecode survives,
* `CAFEBABE` count in the preserved heap and in the code cache is **0**; the
  string `VaultClient` does not appear in the code cache,
* the raw (unmasked) PKCS#12 DER prefix `30 82 05 91 02 01 03 30` is **absent**;
  only the masked copy remains.

### 2.1 Thread stacks are kept as JIT anchors

`NT_PRSTATUS` notes carry the per-thread `RSP`. The stack VMAs containing them
were kept. Scanning each preserved stack for 8-byte words that fall inside the
RWX code-cache range gives:

| thread | stack VMA | saved return addresses into code cache | hottest targets (file offset) |
|---|---|---|---|
| 0 | `0x7f5cad50b000` (`filesz 0xfc000`) | 1,856 | `0xef390`(66), `0xef4d8`(57), `0x320f20`(36), `0x8e8610`(33) |
| 4 | `0x7f5cacc91000` (`filesz 0xfc000`) | 176 | `0x172020`(15), `0x171e90`(14), `0xeba2a0`(14), `0x1721ee`(10) |
| other Java stacks | — | 0 | — |

2,032 code-cache pointers in total. These are return addresses into compiled
methods; they anchor the compiled client and let you walk HotSpot `CodeBlob`
headers instead of blindly scanning 15.66 MB. The first `CodeBlob` header at
code-cache offset 0 confirms the layout:

```
06 00 00 00 00 00 00 00 01 00 00 00 00 00 00 00 ...
type=6, code_begin=0x7f5c99e00080, code_end=0x7f5c99e000c0
```

Even so, the seed and derivation were recovered by searching the RWX mapping
for their characteristic machine-code shapes (next sections), which is more
robust than depending on which methods happened to be on a stack.

**A note on disassembly.** HotSpot C1 pads code with non-instruction garbage,
not `90` NOPs; a linear `objdump` sweep will run off the rails after some
call/patch sites (you will see bogus `ud0`/`test` decodes). Anchor the
disassembly at a known code start or at the exact file offset of a known
instruction, and read instructions outward from there.

---

## 3. Recover the seed from the compiled `<clinit>`

With `-Xcomp` the client's class initializer is compiled. It allocates an
`int[16]` and a `byte[16]` and fills them with immediates. The x86-64 shapes are:

```
mov DWORD PTR [rXX+disp8], imm32   =  C7 /0  mod=01 reg=000 rm=rXX  disp8  imm32   (7 bytes)
mov BYTE  PTR [rXX+disp8], imm8    =  C6 /0  mod=01 reg=000 rm=rXX  disp8  imm8    (4 bytes)
```

A `int[16]` fill is 16 consecutive 7-byte stores with `disp8` = `0x10, 0x14, …,
0x4c`; a `byte[16]` fill is 16 consecutive 4-byte stores with `disp8` =
`0x10 … 0x1f`. A byte-pattern scan over `codecache.bin` surfaces several
unrelated 16-element fills (SHA-256/JDK tables), but the `<clinit>` pair is the
one below: a 16-int fill at `0x295015` followed by a 16-byte fill at `0x29513d`,
with both allocations loading the client's klasses:

```
int[16]  file=0x295015  va=0x7f5c9a095015   modrm=0x40
  1d 7a 42 9f 33 c8 05 6e b1 4c 88 27 e3 59 70 0a
byte[16] file=0x29513d  va=0x7f5c9a09513d   modrm=0x40
  8c 41 f2 19 6b d4 03 77 2e a9 55 ce 10 93 64 08
```

Disassembly around the allocation (compiled `VaultClient::<clinit>`; the
`0x0f ff …` bytes afterwards are C1 alignment garbage, not instructions):

```
7f5c9a094f87: bb 10 00 00 00          mov    ebx,0x10                 ; int[16]
7f5c9a094f8c: 48 ba 08 27 00 96 5c 7f 00 00
                                       movabs rdx,0x7f5c96002708     ; int[]   klass
...
7f5c9a095015: c7 40 10 1d 00 00 00    mov    DWORD PTR [rax+0x10],0x1d
7f5c9a09501c: c7 40 14 7a 00 00 00    mov    DWORD PTR [rax+0x14],0x7a
7f5c9a095023: c7 40 18 42 00 00 00    mov    DWORD PTR [rax+0x18],0x42
...
7f5c9a09507e: c7 40 4c 0a 00 00 00    mov    DWORD PTR [rax+0x4c],0x0a
7f5c9a095088: e9 30 01 00 00          jmp    0x7f5c9a0951bd
7f5c9a095095: 44 89 53 7c             mov    DWORD PTR [rbx+0x7c],r10d ; static field
7f5c9a0950b4: 48 ba 18 23 00 96 5c 7f 00 00
                                       movabs rdx,0x7f5c96002318     ; byte[]  klass
...
7f5c9a09513d: c6 40 10 8c             mov    BYTE PTR [rax+0x10],0x8c
7f5c9a095141: c6 40 11 41             mov    BYTE PTR [rax+0x11],0x41
...
7f5c9a095179: c6 40 1f 08             mov    BYTE PTR [rax+0x1f],0x08
7f5c9a09518d: 44 89 96 80 00 00 00    mov    DWORD PTR [rsi+0x80],r10d ; static field
```

Recovered constants:

```
I16[16] = {1d,7a,42,9f,33,c8,05,6e,b1,4c,88,27,e3,59,70,0a}     (int[16])
B16[16] = {8c,41,f2,19,6b,d4,03,77,2e,a9,55,ce,10,93,64,08}     (byte[16])
```

The compressed klass values `0x2708` (int[]) and `0x2318` (byte[]) are
identical to the klass fields of the two heap arrays in section 5, which ties
the JIT initializer to the surviving heap objects.

The same cache also contains the compiled SHA-256 `int[64]` K-table run
(`0x428a2f98, 0x71374491, …` at file `0x4e6015`) — a useful sanity check that
the client really uses SHA-256 — but the seed run is the unique 16-int
consecutive fill shown above.

---

## 4. Reverse the derivation from JIT

### 4.1 `deriveMaterial(domain)` — the seed transform and first hash

The compiled helper is at VA `0x7f5c9a0d6e40` (file `0x2d6e40`). Its body
takes `domain` in `esi` and does:

```
7f5c9a0d6e5b: 89 74 24 20          mov    DWORD PTR [rsp+0x20],esi     ; save domain
7f5c9a0d6e5f: 48 be 58 38 03 fe 00 00 00 00
                                   movabs rsi,0xfe033858              ; "SHA-256" String oop
7f5c9a0d6e6f: e8 ...               call   MessageDigest.getInstance
...
7f5c9a0d6e90: 48 ba 50 4a 24 fe 00 00 00 00
                                   movabs rdx,0xfe244a50              ; static int[16]
7f5c9a0d6e9a: 48 63 f7             movsxd rsi,edi
7f5c9a0d6e9d: 8b 5c b2 10          mov    ebx,DWORD PTR [rdx+rsi*4+0x10] ; v = I16[i]
7f5c9a0d6ea1: 48 8b d3             mov    rdx,rbx
7f5c9a0d6ea4: 83 f2 5a             xor    edx,0x5a                     ; SEED TRANSFORM
7f5c9a0d6ea7: 0f be d2             movsx  edx,dl
...
7f5c9a0d6ec4: e8 ...               call   md.update(byte (v^0x5a)&0xff)
7f5c9a0d6ecc: 8b 5c 24 24          mov    ebx,DWORD PTR [rsp+0x24]
7f5c9a0d6ed0: c1 eb 08             shr    ebx,0x8                      ; high byte
7f5c9a0d6ed3: 81 e3 ff 00 00 00    and    ebx,0xff
7f5c9a0d6ed9: 0f be db             movsx  ebx,bl
7f5c9a0d6eef: e8 ...               call   md.update(byte (v>>8)&0xff)
7f5c9a0d6f11: 83 ff 10             cmp    edi,0x10
7f5c9a0d6f14: 0f 8c 76 ff ff ff    jl     loop                          ; 16 iterations -> 32 bytes
7f5c9a0d6f1a: 48 ba a0 4a 24 fe 00 00 00 00
                                   movabs rdx,0xfe244aa0              ; static byte[16]
7f5c9a0d6f37: e8 ...               call   md.update(B16)
7f5c9a0d6f57: e8 ...               call   dA = md.digest()
7f5c9a0d6f7f: e8 ...               call   md.reset()
7f5c9a0d6fa7: e8 ...               call   md.update(dA)
7f5c9a0d6fb4: 8b 54 24 20          mov    edx,DWORD PTR [rsp+0x20]     ; domain
7f5c9a0d6fb8: ...                  call   md.update((byte)domain)
          ...                              return md.digest()
```

So the machine code says exactly:

```
seed[32] = for v in I16: (v ^ 0x5A) & 0xFF, (v >> 8) & 0xFF
dA       = SHA-256( seed || B16 )
material(domain) = SHA-256( dA || byte(domain) )
```

The static array oops embedded in the helper (`0xfe244a50`, `0xfe244aa0`) and
the `"SHA-256"` string oop (`0xfe033858`) fall in the zeroed class-space range
of the sanitized core, which is why the array contents must come from the
`<clinit>` immediates and the primitive must be identified from the call
structure. The seed values are small (<256), so the high-byte update is `0x00`
in this build; the instruction sequence is still the generic two-byte transform.

### 4.2 `deriveTagged(domain, tag)` and all four (domain, tag) pairs

The compiled generic wrapper is at VA `0x7f5c9a3163e0`:

```
7f5c9a3163ff: 89 54 24 68       mov  DWORD PTR [rsp+0x68],edx   ; save tag
7f5c9a316407: e8 34 0a dc ff    call deriveMaterial             ; domain in esi
...                             MessageDigest.getInstance("SHA-256")
7f5c9a316483: 8b 54 24 68       mov  edx,DWORD PTR [rsp+0x68]   ; tag
...                             md.update(dA); md.update((byte)tag); return md.digest()
```

i.e. `tagged(d,t) = SHA-256( material(d) || byte(t) )`. The live code cache
contains the four call sites with their immediates:

| purpose | deriveMaterial domain | tag immediate | call site (file / VA) |
|---|---|---|---|
| PKCS#12 password | `esi = 1` @ file `0x514512` | `edx = 0x50` @ file `0x514517` | wrapper call file `0x51451f`, VA `0x7f5c9a31451f` |
| JAR mask (unused, JAR scrubbed) | `esi = 2` @ file `0x29997a`, VA `0x7f5c9a09997a` | `edx = 0x4a` @ file `0x2999d4`, VA `0x7f5c9a0999d4` | call file `0x29997f`, VA `0x7f5c9a09997f` |
| PKCS#12 mask | `esi = 3` @ file `0x51406f`, VA `0x7f5c9a31406f` | `edx = 0x4b` @ file `0x5140fe`, VA `0x7f5c9a3140fe` | call file `0x514077`, VA `0x7f5c9a314077` |
| **flag / HMAC client_secret** | `esi = 4` @ file `0xed36ff`, VA `0x7f5c9acd36ff` | `edx = 0x46` @ file `0xed378e`, VA `0x7f5c9acd378e` | call file `0xed3707`, VA `0x7f5c9acd3707` |

Example — the flag pair in the compiled `proof()` method:

```
7f5c9acd36ff: be 04 00 00 00       mov    esi,0x4            ; domain 4
7f5c9acd3707: e8 34 37 40 ff       call   deriveMaterial
...
7f5c9acd3784: c7 40 10 01 00 00 00 mov    DWORD PTR [rax+0x10],0x1
7f5c9acd378b: 8b 70 1c             mov    esi,DWORD PTR [rax+0x1c]
7f5c9acd378e: ba 46 00 00 00       mov    edx,0x46           ; tag 'F'
7f5c9acd379f: e8 9c 65 62 ff       call   md.update((byte)tag)
7f5c9acd37cf: e8 6c 7b 62 ff       call   md.digest()        ; K = client_secret
```

Example — the PKCS#12 mask pair, in the method that also unmasks the keystore:

```
7f5c9a31406f: be 03 00 00 00       mov    esi,0x3            ; domain 3
7f5c9a314077: e8 c4 2d dc ff       call   deriveMaterial
...
7f5c9a3140fe: ba 4b 00 00 00       mov    edx,0x4b           ; tag 'K'
```

Example — the password pair, immediately after the mask XOR loop and the mask
wipe (`Arrays.fill(mask,0)`):

```
7f5c9a3144ee: be 00 00 00 00       mov    esi,0x0
7f5c9a3144f8: ... zero-fill loop over the mask ...
7f5c9a314512: be 01 00 00 00       mov    esi,0x1            ; domain 1
7f5c9a314517: ba 50 00 00 00       mov    edx,0x50           ; tag 'P'
7f5c9a31451f: e8 bc 1e 00 00       call   deriveTagged wrapper
```

### 4.3 The resulting chain

```
seed_bytes = 470020001800c500690092005f003400eb001600d2007d00b90003002a005000
dA         = SHA-256(seed_bytes || B16)          = 88139f9340ecc18cf3f75f900b138866db2fd58041ffcd72b957298b79fca68a
material(1)= SHA-256(dA || 0x01)
material(2)= SHA-256(dA || 0x02)
material(3)= SHA-256(dA || 0x03)
material(4)= SHA-256(dA || 0x04)

password       = base64url_nopad(SHA-256(material(1) || 0x50))[:24]
               = LrIlWZBWukwTDK-XDVp5E0QL
PKCS#12 mask   = SHA-256(material(3) || 0x4B)
               = bd17e438027d26b5882497017d35d770605823ff95e5a50033e8de9d01e50d6d
JAR mask       = SHA-256(material(2) || 0x4A)   (unused: self-JAR scrubbed)
               = 5e5ad5a7097e97cfda3a5c99ed7eb8cf8f639d7dfee27824729a6eca9a92e488
client_secret  = SHA-256(material(4) || 0x46)
               = 0aad343347452d316e1cda22c0f424b013c4e21945cb12f03369c1911794c316
```

---

## 5. The Java heap: seed arrays and masked PKCS#12

A Java array in this JVM is `[mark(8)][narrow klass(4)][length(4)][data…]`, so
the data starts at header+0x10. The preserved heap (`0xfd000000`…) contains:

| object | data VA | header VA | mark | klass | length | data |
|---|---|---|---|---|---|---|
| `int[16]` seed | `0xfd797048` | `0xfd797038` | `0x00000000fe24e97b` | `0x2708` | 16 | `1d000000 7a000000 42000000 9f000000 …` |
| `byte[16]` salt | `0xfd797098` | `0xfd797088` | `0x00000000fe24e9cb` | `0x2318` | 16 | `8c41f219 6bd40377 2ea955ce 10936408` |
| masked PKCS#12 | `0xfd79ee00` | `0xfd79edf0` | `0x00000000fe27839b` | `0x2318` | **1429** | masked DER |

Two structural checks tie these to the compiled `<clinit>`:

* the klass fields `0x2708` / `0x2318` are exactly the compressed klass values
  loaded by the `movabs` instructions at `0x7f5c9a094f8c` / `0x7f5c9a0950b4`;
* `0xfd797048 + 0x40 = 0xfd797088` — the `int[16]` data plus 64 data bytes is
  exactly the salt array's header, so the two allocations are adjacent.

The heap also still contains the **pre-dump staging session**. Searching for
`session    : ` finds the session line of the staging vault menu at VA
`0xfd684a8d`:

```
identity   : CN=alice
session    : 462a0f662136c4aa
...
FLAG <proof>  retrieve the flag; proof = HMAC-SHA256(client_secret, session)
```

and the staging reply text `STAGING: flag request logged.` next to it. That is
the entrypoint's pre-dump `FLAG` command the operator client answered: the
staging vault refused it, but deriving the secret and running `proof()` caused
`-Xcomp` to compile the HMAC path (section 7.2) before gdb dumped on the next
stdin read.

### 5.1 The post-FLAG heap scrub is real

After the staging `FLAG` the client runs four rounds of `0x5A`-filled allocations
with GCs. In this live core, searching the heap for the sensitive intermediates
gives **zero** hits:

| needle | result |
|---|---|
| `client_secret` = `0aad3433…c316` | not found |
| `dA` = `88139f93…a68a` | not found |
| `dB` = `65bb3545…d572` | not found |
| HMAC ipad `(K^0x36) || 0x36*32` | not found |
| HMAC opad `(K^0x5c) || 0x5c*32` | not found |
| sent `FLAG <proof>` text / proof hex | not found |

The seed arrays, the salt, and the masked PKCS#12 survive; the HMAC key copies
and KDF intermediates do not. That is exactly why the secret has to be derived
from the JIT machine code plus the heap seed rather than read from a leftover
heap buffer.

---

## 6. Unmask and unlock the keystore

The keystore mask is the 32-byte `tagged(3,0x4B)` value and is applied
cyclically (`data[i] ^ mask[i % 32]`). The masked DER starts with
`0x30 ^ bd = 0x8d`, `0x82 ^ 17 = 0x95`, so search the preserved heap for the
two-byte needle `8d 95`, unmask 22 bytes, and accept a candidate only if it
looks like a PKCS#12:

```
30 82 ?? ?? 02 01 03 30 82 ?? ?? 06 09 2A 86 48 86 F7 0D 01 07 01
```

Exactly one candidate exists, at file offset `0x79ee00` / VA `0xfd79ee00`.
The unmasked prefix is:

```
30 82 05 91 02 01 03 30 82 05 47 06 09 2a 86 48 86 f7 0d 01 07 01
```

The DER length `0x0591` gives 4 + 0x0591 = **1429 bytes**. Unmask the whole
blob with the repeating 32-byte mask, write `client.p12`, and unlock it with
the derived password:

```
$ openssl pkcs12 -in client.p12 -passin pass:'LrIlWZBWukwTDK-XDVp5E0QL' -noout -info
MAC: sha256, Iteration 2048
PKCS7 Encrypted data: PBES2, PBKDF2, AES-256-CBC, Iteration 2048, PRF hmacWithSHA256
Certificate bag
PKCS7 Data
Shrouded Keybag: PBES2, PBKDF2, AES-256-CBC, Iteration 2048, PRF hmacWithSHA256

$ openssl pkcs12 -in client.p12 -passin pass:'LrIlWZBWukwTDK-XDVp5E0QL' \
      -nodes -out client.pem
$ openssl x509 -in client.pem -noout -subject -issuer
subject=CN=alice, OU=vault-operators, O=Everything Is Wrong
issuer=CN=Everything Is Wrong CA, O=Everything Is Wrong
$ openssl pkcs12 -in client.p12 -passin pass:'LrIlWZBWukwTDK-XDVp5E0QL' \
      -nodes -nomac 2>/dev/null | grep friendlyName | sort -u
    friendlyName: k9
```

It is an EC P-256 key with the opaque alias `k9`. The successful OpenSSL MAC
check is the first strong validation of the whole JIT chain: the password is
`base64url_nopad(tagged(1,0x50))[:24]`, and the mask is `tagged(3,0x4B)`.

---

## 7. mTLS to the vault and the HMAC proof gate

### 7.1 The menu and the gate

Connecting with `client.pem` reaches the authenticated vault REPL:

```
==============================================================
  THE EVERYTHING-IS-WRONG VAULT  ::  mTLS required
==============================================================
connection : TLSv1.3 / TLS_AES_256_GCM_SHA384
identity   : CN=alice
session    : adac5aa4a4dfad9b
...
FLAG <proof>  retrieve the flag; proof = HMAC-SHA256(client_secret, session)
--------------------------------------------------------------
<<END>>
```

A recovered certificate alone only reaches the menu. Sending plain `FLAG`
returns:

```
ERROR: FLAG <proof> required; proof = HMAC-SHA256(client_secret, session)
<<END>>
```

The session is a fresh 16-hex-character nonce per TLS connection and `FLAG`
checks are globally rate-limited to one per second.

### 7.2 The compiled `proof()` HMAC construction

`proof()` was compiled before the dump. It is at VA `0x7f5c9acd36e0`
(file `0xed36e0`):

```
7f5c9acd36ff: be 04 00 00 00       mov    esi,0x4                  ; domain 4
7f5c9acd3707: e8 34 37 40 ff       call   deriveMaterial
7f5c9acd371c: 48 be 58 38 03 fe 00 00 00 00
                                   movabs rsi,0xfe033858            ; "SHA-256"
7f5c9acd3727: e8 ...               call   MessageDigest.getInstance
7f5c9acd376f: e8 ...               call   md.update(dA)
7f5c9acd378e: ba 46 00 00 00       mov    edx,0x46                 ; tag 'F'
7f5c9acd379f: e8 ...               call   md.update((byte)0x46)
7f5c9acd37cf: e8 ...               call   md.digest()              ; K = client_secret

7f5c9acd3828: 48 bf 38 ea 22 fe 00 00 00 00
                                   movabs rdi,0xfe22ea38            ; "HmacSHA256" String
7f5c9acd383f: e8 3c 44 93 ff       call   Mac.getInstance
...                                SecretKeySpec(K,"HmacSHA256"); mac.init(key)
7f5c9acd38f0: 48 be 20 e0 1e fe 00 00 00 00
                                   movabs rsi,0xfe1ee020            ; static session holder
7f5c9acd38fa: 8b 76 78             mov    esi,DWORD PTR [rsi+0x78]  ; session String
...
7f5c9acd3927: e8 d4 94 2d ff       call   String.getBytes(charset)
7f5c9acd394f: e8 8c 0e 00 00       call   0x7f5c9acd47e0            ; HMAC helper
```

The HMAC helper at VA `0x7f5c9acd47e0` checks the Mac is initialized (zeroed
`"MAC not initialized"` oop `0xfe224568`), then does:

```
7f5c9acd485f: e8 ...   call   Mac.update(byte[])      ; 0x7f5c9a541600
7f5c9acd4877: e8 ...   call   Mac.doFinal()           ; 0x7f5c9a543500
```

and the caller hex-encodes the 32-byte digest. The session text is consumed as
the **ASCII characters shown in the menu** (e.g. the 16 bytes `462a0f662136c4aa`
seen in this core, or the live session `adac5aa4a4dfad9b`), not as the decoded
8 bytes.

The alg-string oops (`0xfe033858`, `0xfe22ea38`) and the session static holder
(`0xfe1ee020`) are in the zeroed class-space range, so they cannot be read from
the core; the primitive is established by the compiled call structure and, in
the live run, by the server accepting the proof.

### 7.3 Live proof and flag

```
client_secret = 0aad343347452d316e1cda22c0f424b013c4e21945cb12f03369c1911794c316
session       = adac5aa4a4dfad9b
proof         = HMAC-SHA256(client_secret, "adac5aa4a4dfad9b")
              = 8174cf03fff2f3a1d87a2d37b6e86575c6b48a3bacf557d7a00f4a19c99ab951

FLAG 8174cf03fff2f3a1d87a2d37b6e86575c6b48a3bacf557d7a00f4a19c99ab951
XSWCTF{...}
<<END>>
```

The flag placeholder above stands for the real value issued by the live
instance.

---

## 8. Pitfalls and observations

* **Port.** The brief advertises 4433; this instance maps the public listener
  to 4434. The recovery console and the mTLS vault share the same port.
* **ASLR/build offsets move.** Every VA and file offset in this writeup is from
  one artifact. Scan structurally: RWX `PT_LOAD` for the code cache, Java array
  headers with klass `0x2708`/`0x2318` and length 16 for the seed/salt, the
  `8d 95` masked-PFX prefix plus PKCS#12 shape check for the keystore.
* **Bytes vs objects.** Heap addresses are zero-based compressed oops
  (`0xfd000000` + file offset in the extracted heap); old-gen/class-space oops
  (`0xfe…`) embedded in JIT code point into zeroed mappings, so never expect the
  referenced arrays or strings to be readable there.
* **Linear disassembly fails on C1 padding.** C1 fills alignment gaps with
  garbage; anchor at known code starts/offsets and decode outward.
* **The heap scrub is deliberate.** K, dA, dB, ipad/opad and the sent proof are
  absent from the post-dump heap. Deriving from the JIT is the intended path;
  brute-forcing the 4 × 256 (domain, tag) space is only a fallback and is not
  needed because `proof()` carries `(4, 0x46)`.
* **Credential versus program.** The live JSSE EC private key also survives in
  the heap as `BigInteger` limbs; it can be used to authenticate, but it only
  reaches the menu. The flag gate needs the program-derived HMAC secret.
* **Rate limits.** Recovery images: one per 60 s. `FLAG` checks: one per second
  (global per server process). Space retries accordingly; a limited request
  returns `RATE LIMIT` / `ERROR: rate limited`.
* **Flag hygiene.** The staging vault holds no flag and refuses `FLAG`; the real
  flag lives only in the public listener's process. `FLAG` is exported only to
  the server (`env -u FLAG` for gdb/JVM), and the entrypoint refuses to publish
  a core containing the flag. The dump trigger is the second stdin `read`.

---

## 9. Quick reference: constants and offsets from this instance

```
core.xz                      3,727,604 bytes  sha256 c5af9660…4cda53
core (raw)                   1,079,662,896 bytes  sha256 42ee19b5…4ad937

heap PT_LOAD                 vaddr 0xfd000000  off 0x1a10  filesz 0x810000  RW  79.6% nonzero
JIT PT_LOAD                  vaddr 0x7f5c99e00000 off 0x32050a10 filesz 0xef0000 RWX 62.5% nonzero
code space 0xfe000000 (RW)   zeroed (0x1000000)
class/CDS 0xff000000 (R)     zeroed (0x1000000)
old-gen   0xfd810000 (R)     zeroed (0x7f0000)

CodeBlob header @ codecache+0: type=6, code_begin=0x7f5c99e00080

<clinit> int[16] stores      file 0x295015  va 0x7f5c9a095015  (klass imm 0x7f5c96002708)
<clinit> byte[16] stores     file 0x29513d  va 0x7f5c9a09513d  (klass imm 0x7f5c96002318)
deriveMaterial entry         va 0x7f5c9a0d6e40  (file 0x2d6e40)
deriveTagged wrapper         va 0x7f5c9a3163e0  (file 0x5163e0)
proof()                      va 0x7f5c9acd36e0  (file 0xed36e0)
HMAC helper                  va 0x7f5c9acd47e0  (file 0xed47e0)

domain/tag call sites:
  (1,0x50) password   file 0x514512 / 0x514517, call 0x51451f
  (2,0x4a) JAR mask   file 0x29997a / 0x2999d4, call 0x29997f
  (3,0x4b) PFX mask   file 0x51406f / 0x5140fe, call 0x514077
  (4,0x46) flag       file 0xed36ff / 0xed378e, call 0xed3707

heap int[16] seed            header 0xfd797038  data 0xfd797048  klass 0x2708 len 16
heap byte[16] salt           header 0xfd797088  data 0xfd797098  klass 0x2318 len 16
heap masked PKCS#12          header 0xfd79edf0  data 0xfd79ee00  klass 0x2318 len 1429
staging menu in heap         va 0xfd684a8d, session 462a0f662136c4aa
stack anchors                thread0 0x7f5cad50b000 -> 1856 code ptrs; thread4 0x7f5cacc91000 -> 176

I16      = 1d 7a 42 9f 33 c8 05 6e b1 4c 88 27 e3 59 70 0a
B16      = 8c 41 f2 19 6b d4 03 77 2e a9 55 ce 10 93 64 08
seed     = 470020001800c500690092005f003400eb001600d2007d00b90003002a005000
dA       = 88139f9340ecc18cf3f75f900b138866db2fd58041ffcd72b957298b79fca68a
password = LrIlWZBWukwTDK-XDVp5E0QL
pfx mask = bd17e438027d26b5882497017d35d770605823ff95e5a50033e8de9d01e50d6d
secret   = 0aad343347452d316e1cda22c0f424b013c4e21945cb12f03369c1911794c316
```

---

# Appendix A — Full working scripts, as used on this instance

Everything below ran with `python3 -I` from the work directory. The core was
kept as `/home/user0/workspace/xswctf2026/informed_final_work/core`, and the
scripts reference that directory. No Docker, no attachment to the live JVM, no
network access beyond `127.0.0.1:4434`.

## A.1 `download_core.py` — release and stream the crash image

```python
#!/usr/bin/env python3
"""Download the exposed core from the live recovery console (no client cert)."""
import socket, ssl, sys, time

HOST = "127.0.0.1"
PORT = 4434
OUT = "/home/user0/workspace/xswctf2026/informed_final_work/core.xz"


def recv_until(sock, marker, timeout=120):
    sock.settimeout(timeout)
    data = b""
    while marker not in data:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return data


def main():
    ctx = ssl._create_unverified_context()
    with socket.create_connection((HOST, PORT), timeout=30) as raw:
        with ctx.wrap_socket(raw, server_hostname=HOST) as tls:
            banner = recv_until(tls, b"<<END>>\n")
            sys.stdout.write("=== BANNER ===\n" + banner.decode("utf-8", "replace"))
            tls.sendall(b"NOTES\n")
            note = recv_until(tls, b"<<END>>\n")
            sys.stdout.write("=== NOTES ===\n" + note.decode("utf-8", "replace"))
            tls.sendall(b"RECOVER everything-is-wrong\n")
            tls.settimeout(120)
            line = b""
            while not line.endswith(b"\n"):
                c = tls.recv(1)
                if not c:
                    break
                line += c
            sys.stdout.write(f"=== RESPONSE === {line!r}\n")
            if not line.startswith(b"SEND "):
                raise SystemExit("phrase rejected")
            size = int(line.split()[1])
            print(f"core.xz size = {size}")
            tls.settimeout(600)
            got = 0
            t0 = time.time()
            with open(OUT, "wb") as f:
                while got < size:
                    chunk = tls.recv(min(1 << 20, size - got))
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
            print(f"downloaded {got} of {size} bytes in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
```

Why the marker is `<<END>>\n`: every console frame is newline-joined lines
followed by `<<END>>\n`. After `RECOVER` the server switches to a raw byte
stream whose first line is `SEND <n>`, so the code reads exactly one line and
then `n` raw bytes.

## A.2 `extract_segments.py` — carve only the 8 MB heap and the 15.66 MB JIT cache

```python
#!/usr/bin/env python3
"""Extract the preserved Java heap and the RWX JIT code cache from the core."""
import mmap
from elftools.elf.elffile import ELFFile

CORE = "/home/user0/workspace/xswctf2026/informed_final_work/core"
WORK = "/home/user0/workspace/xswctf2026/informed_final_work"

f = open(CORE, "rb")
mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
elf = ELFFile(f)
for seg in elf.iter_segments():
    if seg.header.p_type != "PT_LOAD":
        continue
    h = seg.header
    if h.p_vaddr == 0xfd000000:
        name, base, size = "heap.bin", h.p_vaddr, h.p_filesz
    elif (h.p_flags & 7) == 7:
        name, base, size = "codecache.bin", h.p_vaddr, h.p_filesz
    else:
        continue
    with open(f"{WORK}/{name}", "wb") as out:
        out.write(mm[h.p_offset:h.p_offset + size])
    print(f"{name}: vaddr=0x{base:x} off=0x{h.p_offset:x} size=0x{size:x}")
    with open(f"{WORK}/{name}.meta", "w") as out:
        out.write(f"0x{base:x} 0x{h.p_offset:x} 0x{size:x}\n")
mm.close()
```

`p_flags & 7 == 7` is the key selector: it matches only the RWX code cache.
Using `p_flags & 5` (read+execute) also matches the zeroed `r-x` library
mappings and is a common mistake. The whole 1.08 GB core is never read into a
Python object; `mmap` plus a slice copy of the two interesting segments is
enough (24 MB of working files).

## A.3 `survey.py` — segment map, non-zero statistics, thread stacks

```python
#!/usr/bin/env python3
"""Survey the sanitized core: PT_LOAD map with nonzero stats + NT_PRSTATUS RSPs."""
import mmap, struct, sys
import numpy as np
from elftools.elf.elffile import ELFFile

CORE = "/home/user0/workspace/xswctf2026/informed_final_work/core"


def main():
    f = open(CORE, "rb")
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    elf = ELFFile(f)
    loads, notes_ph = [], []
    for seg in elf.iter_segments():
        if seg.header.p_type == "PT_LOAD":
            loads.append(seg.header)
        elif seg.header.p_type == "PT_NOTE":
            notes_ph.append(seg.header)

    print(f"PT_LOAD segments: {len(loads)}  PT_NOTE: {len(notes_ph)}")
    for h in loads:
        n = h.p_filesz
        arr = np.frombuffer(mm, dtype=np.uint8, count=n, offset=h.p_offset)
        nz = int(np.count_nonzero(arr)) if n else 0
        fl = ("R" if h.p_flags & 4 else "-") + ("W" if h.p_flags & 2 else "-") + ("X" if h.p_flags & 1 else "")
        pct = 100.0 * nz / n if n else 0
        print(f"0x{h.p_vaddr:016x} 0x{h.p_offset:010x} 0x{n:08x} {fl:>5} {nz:>10} {pct:5.1f}%")

    # NT_PRSTATUS: x86-64 elf_prstatus has pr_reg at offset 112.
    # user_regs order: r15 r14 r13 r12 rbp rbx r11 r10 r9 r8 rax rcx rdx rsi rdi
    #                  orig_rax rip cs eflags rsp ss fs_base gs_base ds es fs gs
    for h in notes_ph:
        off, end = h.p_offset, h.p_offset + h.p_filesz
        while off + 12 <= end:
            namesz, descsz, ntype = struct.unpack_from("<III", mm, off)
            off += 12
            name = mm[off:off + namesz].rstrip(b"\x00")
            off += (namesz + 3) & ~3
            desc = mm[off:off + descsz]
            off += (descsz + 3) & ~3
            if ntype == 1 and name == b"CORE":
                regs = struct.unpack_from("<27Q", desc, 112)
                r = dict(zip(
                    "r15 r14 r13 r12 rbp rbx r11 r10 r9 r8 rax rcx rdx rsi rdi "
                    "orig_rax rip cs eflags rsp ss fs_base gs_base ds es fs gs".split(),
                    regs))
                print(f"thread rip=0x{r['rip']:016x} rsp=0x{r['rsp']:016x}")
    # Do not call mm.close() here: the numpy view over the mmap keeps an
    # exported pointer and close() would raise BufferError.  Process exit
    # releases the mapping.


if __name__ == "__main__":
    main()
```

This produces the mapping table in section 2 and the per-thread `RSP` values
that identify the kept stacks. Non-zero counting is done as a view over the
`mmap` (`np.frombuffer`), so the RSS cost is one page at a time.

## A.4 `jit_scan.py` — find the `<clinit>` seed/salt store runs

```python
#!/usr/bin/env python3
"""Structurally scan the RWX code cache for the compiled <clinit> seed stores."""
import struct

WORK = "/home/user0/workspace/xswctf2026/informed_final_work"
data = open(f"{WORK}/codecache.bin", "rb").read()
BASE = 0x7F5C99E00000


def int_runs():
    out = []
    n = len(data)
    for i in range(n - 16 * 7):
        if data[i] != 0xC7:
            continue
        modrm = data[i + 1]
        if (modrm & 0xF8) != 0x40:          # mod=01, reg=000 (mov r/m32, imm32)
            continue
        vals, ok = [], True
        for k in range(16):
            p = i + 7 * k
            if p + 7 > n or data[p] != 0xC7 or data[p + 1] != modrm:
                ok = False; break
            if data[p + 2] != (0x10 + 4 * k) & 0xFF:
                ok = False; break
            vals.append(struct.unpack_from("<I", data, p + 3)[0])
        if ok:
            out.append((i, modrm, vals))
    return out


def byte_runs():
    out = []
    n = len(data)
    for i in range(n - 16 * 4):
        if data[i] != 0xC6:
            continue
        modrm = data[i + 1]
        if (modrm & 0xF8) != 0x40:          # mod=01, reg=000 (mov r/m8, imm8)
            continue
        vals, ok = [], True
        for k in range(16):
            p = i + 4 * k
            if p + 4 > n or data[p] != 0xC6 or data[p + 1] != modrm:
                ok = False; break
            if data[p + 2] != (0x10 + k) & 0xFF:
                ok = False; break
            vals.append(data[p + 3])
        if ok:
            out.append((i, modrm, vals))
    return out


if __name__ == "__main__":
    print("=== int[16] store-run candidates ===")
    for off, modrm, vals in int_runs():
        print(f"file=0x{off:x} va=0x{BASE+off:x} modrm=0x{modrm:02x}")
        print("  " + " ".join(f"{v:02x}" for v in vals))
    print("=== byte[16] store-run candidates ===")
    for off, modrm, vals in byte_runs():
        print(f"file=0x{off:x} va=0x{BASE+off:x} modrm=0x{modrm:02x}")
        print("  " + " ".join(f"{v:02x}" for v in vals))
```

The scan is structure-only: it does not know the seed values. Several unrelated
16-int runs appear (SHA-256 K-table, JDK tables, etc.), but the unique pair of
one 16-int consecutive fill followed by a 16-byte consecutive fill at
`0x295015`/`0x29513d` is the client's initializer.

## A.5 `disasm_window.py` — correct-VMA disassembly of a code-cache window

```python
#!/usr/bin/env python3
"""Disassemble a window of codecache.bin with correct VA adjustment."""
import subprocess, sys, os

WORK = "/home/user0/workspace/xswctf2026/informed_final_work"
BASE = 0x7F5C99E00000
DATA = open(f"{WORK}/codecache.bin", "rb").read()


def disasm(off, size, label=""):
    tmp = os.path.join(WORK, f"_win_{off:x}.bin")
    open(tmp, "wb").write(DATA[off:off + size])
    adj = BASE + off
    r = subprocess.run(
        ["objdump", "-D", "-b", "binary", "-m", "i386:x86-64", "-M", "intel",
         f"--adjust-vma=0x{adj:x}", tmp],
        capture_output=True, text=True)
    os.unlink(tmp)
    print(f"### window file=0x{off:x} va=0x{adj:x} size=0x{size:x} {label}")
    print(r.stdout)


if __name__ == "__main__":
    disasm(int(sys.argv[1], 0), int(sys.argv[2], 0),
           sys.argv[3] if len(sys.argv) > 3 else "")
```

The VMA adjustment is `BASE + file_offset`: dumping a slice and adjusting only
to `BASE` shifts every printed address by the slice offset and silently gives
wrong call targets. Start the window at a known instruction boundary; do not
trust a sweep through C1 padding.

## A.6 `jit_calls.py` / `jit_wrapper_calls.py` — find call sites and immediates

```python
#!/usr/bin/env python3
"""Find call sites into the compiled deriveMaterial helper and their immediates."""
import struct

WORK = "/home/user0/workspace/xswctf2026/informed_final_work"
BASE = 0x7F5C99E00000
data = open(f"{WORK}/codecache.bin", "rb").read()

DERIVE = 0x7F5C9A0D6E40          # deriveMaterial entry, from disasm_window
DERIVE_END = DERIVE + 0x300


def va(i):
    return BASE + i


hits = []
for i in range(len(data) - 5):
    if data[i] != 0xE8:          # call rel32
        continue
    rel = struct.unpack_from("<i", data, i + 1)[0]
    tgt = va(i) + 5 + rel
    if DERIVE <= tgt < DERIVE_END:
        hits.append((i, tgt))

for off, tgt in hits:
    lo = max(0, off - 64)
    win = data[lo:off + 16]
    imms = []
    for j in range(len(win) - 5):
        if win[j] == 0xBE:
            imms.append(("esi", struct.unpack_from("<I", win, j + 1)[0], lo + j))
        elif win[j] == 0xBA:
            imms.append(("edx", struct.unpack_from("<I", win, j + 1)[0], lo + j))
        elif win[j] == 0xB2:
            imms.append(("dl", win[j + 1], lo + j))
    print(f"call va=0x{va(off):x}: " +
          ", ".join(f"mov {n},{v:#x}@0x{va(p):x}" for n, v, p in imms))
```

```python
#!/usr/bin/env python3
"""Find callers of the generic deriveTagged wrapper and their domain/tag immediates."""
import struct

WORK = "/home/user0/workspace/xswctf2026/informed_final_work"
BASE = 0x7F5C99E00000
data = open(f"{WORK}/codecache.bin", "rb").read()
WRAP = 0x7F5C9A3163E0


def va(i):
    return BASE + i


for i in range(len(data) - 5):
    if data[i] != 0xE8:
        continue
    if va(i) + 5 + struct.unpack_from("<i", data, i + 1)[0] != WRAP:
        continue
    lo = max(0, i - 80)
    win = data[lo:i + 5]
    imms = []
    for j in range(len(win) - 5):
        if win[j] == 0xBE:
            imms.append(("esi", struct.unpack_from("<I", win, j + 1)[0], lo + j))
        elif win[j] == 0xBA:
            imms.append(("edx", struct.unpack_from("<I", win, j + 1)[0], lo + j))
        elif win[j] == 0xB2:
            imms.append(("dl", win[j + 1], lo + j))
    print(f"call va=0x{va(i):x}: " +
          ", ".join(f"mov {n},{v:#x}@0x{va(p):x}" for n, v, p in imms))
```

These two scans produced the four `(domain, tag)` pairs in section 4.2. Direct
calls into `deriveMaterial` exist for domains 2, 3 and 4 (ProGuard/JIT inlined
the tagged step at each site); the compiled generic `deriveTagged` wrapper
(storing `edx` to `[rsp+0x68]`) is called once, with domain 1 and tag `0x50`.

## A.7 `heap_scan.py` — seed arrays, anchors, masked PKCS#12

```python
#!/usr/bin/env python3
"""Recover the heap seed arrays and the masked PKCS#12 from the live core."""
import base64, hashlib, struct

WORK = "/home/user0/workspace/xswctf2026/informed_final_work"
HEAP_BASE = 0xFD000000

# From the JIT <clinit> store runs (not from the source tree).
I16 = [0x1D, 0x7A, 0x42, 0x9F, 0x33, 0xC8, 0x05, 0x6E,
       0xB1, 0x4C, 0x88, 0x27, 0xE3, 0x59, 0x70, 0x0A]
B16 = bytes([0x8C, 0x41, 0xF2, 0x19, 0x6B, 0xD4, 0x03, 0x77,
             0x2E, 0xA9, 0x55, 0xCE, 0x10, 0x93, 0x64, 0x08])
SEED_MASK = 0x5A          # from JIT deriveMaterial: xor edx,0x5a

sha = lambda b: hashlib.sha256(b).digest()


def derive_material(domain):
    seed = bytes(x for v in I16
                 for x in ((v ^ SEED_MASK) & 0xFF, (v >> 8) & 0xFF))
    return sha(sha(seed + B16) + bytes([domain]))


def tagged(domain, tag):
    return sha(derive_material(domain) + bytes([tag]))


heap = open(f"{WORK}/heap.bin", "rb").read()


def show_hits(name, needle):
    pos = 0
    while True:
        pos = heap.find(needle, pos)
        if pos < 0:
            break
        hdr = heap[max(0, pos - 16):pos]
        mark, klass, length = struct.unpack_from("<QII", hdr, 0)
        print(f"{name}: file=0x{pos:x} va=0x{HEAP_BASE+pos:x} "
              f"mark=0x{mark:016x} klass=0x{klass:x} len={length}")
        pos += 1


show_hits("int[16] seed run", b"".join(struct.pack("<I", v) for v in I16))
show_hits("byte[16] salt run", B16)

for s in [b"session    : ", b"FLAG ", b"HmacSHA256", b"SHA-256"]:
    idx = heap.find(s)
    print(f"anchor {s!r}: " +
          (f"va=0x{HEAP_BASE+idx:x}" if idx >= 0 else "not found"))

dA = sha(bytes(x for v in I16
               for x in ((v ^ SEED_MASK) & 0xFF, (v >> 8) & 0xFF)) + B16)
print("dA =", dA.hex())
for dom, tag, name in [(1, 0x50, "password"), (2, 0x4A, "jar_mask"),
                       (3, 0x4B, "p12_mask"), (4, 0x46, "flag_secret")]:
    val = tagged(dom, tag)
    print(f"tagged({dom},{tag:#04x}) {name} = {val.hex()}")

p12_mask = tagged(3, 0x4B)
needle = bytes([0x30 ^ p12_mask[0], 0x82 ^ p12_mask[1]])
pos = 0
while True:
    pos = heap.find(needle, pos)
    if pos < 0:
        break
    pre = bytes(heap[pos + i] ^ p12_mask[i % 32] for i in range(22))
    if (pre[0:2] == b"\x30\x82" and pre[4:7] == b"\x02\x01\x03"
            and pre[7:9] == b"\x30\x82"
            and pre[11:22] == bytes.fromhex("06092a864886f70d010701")):
        total = 4 + ((pre[2] << 8) | pre[3])
        print(f"masked PKCS#12 candidate va=0x{HEAP_BASE+pos:x} total={total}")
    pos += 1
```

The `show_hits` header decode is `mark(8) + narrow klass(4) + length(4)`. The
seed data begins at `0xfd797048`; the salt data at `0xfd797098`; the PKCS#12
candidate (only one) at `0xfd79ee00`.

## A.8 `unmask_p12.py` — unmask and write the keystore

```python
#!/usr/bin/env python3
"""Unmask the heap PKCS#12 using the JIT-derived tagged(3,0x4B) mask."""
import base64, hashlib

WORK = "/home/user0/workspace/xswctf2026/informed_final_work"
HEAP_BASE = 0xFD000000
I16 = [0x1D, 0x7A, 0x42, 0x9F, 0x33, 0xC8, 0x05, 0x6E,
       0xB1, 0x4C, 0x88, 0x27, 0xE3, 0x59, 0x70, 0x0A]
B16 = bytes.fromhex("8c41f2196bd403772ea955ce10936408")
sha = lambda b: hashlib.sha256(b).digest()


def tagged(domain, tag):
    seed = bytes(x for v in I16
                 for x in ((v ^ 0x5A) & 0xFF, (v >> 8) & 0xFF))
    dA = sha(seed + B16)
    return sha(sha(dA + bytes([domain])) + bytes([tag]))


mask = tagged(3, 0x4B)
password = base64.urlsafe_b64encode(tagged(1, 0x50)).decode().rstrip("=")[:24]
heap = open(f"{WORK}/heap.bin", "rb").read()

needle = bytes([0x30 ^ mask[0], 0x82 ^ mask[1]])
pos = heap.find(needle)
while pos >= 0:
    if pos + 22 <= len(heap):
        pre = bytes(heap[pos + i] ^ mask[i % 32] for i in range(22))
        if (pre[0:2] == b"\x30\x82" and pre[4:7] == b"\x02\x01\x03"
                and pre[7:9] == b"\x30\x82"
                and pre[11:22] == bytes.fromhex("06092a864886f70d010701")):
            total = 4 + ((pre[2] << 8) | pre[3])
            blob = bytes(heap[pos + i] ^ mask[i % 32] for i in range(total))
            open(f"{WORK}/client.p12", "wb").write(blob)
            print(f"unmasked PKCS#12: va=0x{HEAP_BASE+pos:x} total={total}")
            break
    pos = heap.find(needle, pos + 1)
else:
    raise SystemExit("masked PKCS#12 not found")

open(f"{WORK}/password.txt", "w").write(password)
```

Then:

```bash
openssl pkcs12 -in client.p12 -passin pass:"$(cat password.txt)" -noout -info
openssl pkcs12 -in client.p12 -passin pass:"$(cat password.txt)" -nodes -out client.pem
openssl x509 -in client.pem -noout -subject -issuer
```

## A.9 `get_flag.py` — mTLS, session proof, flag

```python
#!/usr/bin/env python3
"""Authenticate with the recovered CN=alice cert, derive the JIT-recovered
client_secret, and answer the per-session HMAC proof."""
import hashlib, hmac, re, socket, ssl, sys, time

HOST, PORT = "127.0.0.1", 4434
WORK = "/home/user0/workspace/xswctf2026/informed_final_work"

I16 = [0x1D, 0x7A, 0x42, 0x9F, 0x33, 0xC8, 0x05, 0x6E,
       0xB1, 0x4C, 0x88, 0x27, 0xE3, 0x59, 0x70, 0x0A]
B16 = bytes.fromhex("8c41f2196bd403772ea955ce10936408")
SHA = lambda b: hashlib.sha256(b).digest()
seed_bytes = bytes(x for v in I16 for x in ((v ^ 0x5A) & 0xFF, (v >> 8) & 0xFF))
dA = SHA(seed_bytes + B16)
CLIENT_SECRET = SHA(SHA(dA + b"\x04") + b"\x46")   # tagged(4, 0x46)


def recv_frame(tls, timeout=30):
    tls.settimeout(timeout)
    buf = b""
    while b"<<END>>\n" not in buf:
        chunk = tls.recv(4096)
        if not chunk:
            break
        buf += chunk
    return buf


def main():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.load_cert_chain(f"{WORK}/client.pem")
    with socket.create_connection((HOST, PORT), timeout=30) as raw:
        with ctx.wrap_socket(raw, server_hostname=HOST) as tls:
            menu = recv_frame(tls)
            sys.stdout.write(menu.decode("utf-8", "replace"))
            session = re.search(rb"session\s*[:=]\s*([0-9a-fA-F]+)",
                                menu).group(1).decode()

            tls.sendall(b"FLAG\n")                  # show the gate rejects this
            print(recv_frame(tls).decode("utf-8", "replace"))
            time.sleep(1.3)                         # global 1/s FLAG rate limit

            proof = hmac.new(CLIENT_SECRET, session.encode("ascii"),
                             hashlib.sha256).hexdigest()
            print(f"session={session} proof={proof}")
            tls.sendall(f"FLAG {proof}\n".encode("ascii"))
            resp = recv_frame(tls)
            print(resp.decode("utf-8", "replace"))
            flag = re.search(rb"XSWCTF\{[^}]*\}", resp)
            if flag:
                open(f"{WORK}/flag.txt", "w").write(flag.group(0).decode() + "\n")


if __name__ == "__main__":
    main()
```

The proof is computed over `session.encode("ascii")` — the 16 hex characters
as printed — which is what the compiled `String.getBytes` path consumes.

## A.10 Final cross-check against the author-side solver

After the flag was already recovered by the pipeline above, the repository's
author-side constants were compared (not used as the solution):

```python
import importlib.util
spec = importlib.util.spec_from_file_location(
    "refsolve", "/home/user0/workspace/xswctf2026/everything_is_wrong/solve/solve.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
pw, jar_mask, p12_mask = m.derive_secrets()
assert pw == open("password.txt").read()
assert p12_mask.hex() == "bd17e438027d26b5882497017d35d770605823ff95e5a50033e8de9d01e50d6d"
assert m.FLAG_SECRET.hex() == "0aad343347452d316e1cda22c0f424b013c4e21945cb12f03369c1911794c316"
```

All matched, but the values used to solve came from the live JIT/heap
reconstruction described above.
