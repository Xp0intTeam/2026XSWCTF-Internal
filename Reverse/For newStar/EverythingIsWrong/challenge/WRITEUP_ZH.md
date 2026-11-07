# Everything Is Wrong —— 预期解法（仅 JIT 的 core + 堆内 keystore + HMAC 证明门）

本文是对线上实例 `127.0.0.1:4434` 的预期选手解法（题目说明写的是 4433，本次部署把
公开监听端口映射到了 4434）。下文所有地址、偏移和立即数都直接来自本实例下发的
core 文件。地址会随 ASLR/构建变化，不同实例之间会移动；但结构和方法是稳定的。

## 一图看懂攻击链

```
TLS :4434，不带客户端证书
   -> 崩溃恢复控制台（"EVERYTHING-IS-WRONG"）
   -> NOTES：口令 = 控制台标题，转小写、空格换连字符
   -> RECOVER everything-is-wrong  -> 原始 xz 流 -> core（1.08 GB）
   -> 被清洗的 JVM core：类文件/metaspace/老年代被清零，
      Java 堆 + RWX JIT 代码缓存 + 线程栈保留
   -> 扫描 RWX 缓存：<clinit> 填充 int[16] 种子和 byte[16] 盐
   -> 扫描 RWX 缓存：deriveMaterial() 循环：(v^0x5A)&0xFF、(v>>8)&0xFF，
      SHA256(seed||salt)，再 SHA256(material||domain)
   -> 调用点立即数给出 (domain,tag) = (1,0x50) 密码、
      (2,0x4A) JAR 掩码、(3,0x4B) PKCS#12 掩码、(4,0x46) flag 密钥
   -> 堆：int[16] 种子、byte[16] 盐、掩码后的 PKCS#12（1429 字节）
   -> 用 tagged(3,0x4B) 解掩码、用 tagged(1,0x50) 解锁
      -> CN=alice 的 EC P-256 客户端证书
   -> mTLS 连接 :4434 -> 菜单打印 session nonce
   -> proof = HMAC-SHA256(tagged(4,0x46), <session 文本>)
   -> FLAG <proof> -> XSWCTF{...}
```

下发的压缩镜像为 3,727,604 字节：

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

分析只需要 Java 堆（8 MB）和 RWX JIT 代码缓存（15.66 MB），因此只把这两段抽取成
小文件，从不把 1.08 GB 的 core 整体读进内存：

```
$ python3 extract_segments.py
heap.bin:       vaddr=0xfd000000     off=0x1a10       size=0x810000
codecache.bin:  vaddr=0x7f5c99e00000 off=0x32050a10   size=0xef0000
```

---

## 1. 从恢复控制台释放崩溃镜像

不带客户端证书时，TLS 端口就是一个崩溃恢复控制台：

```
$ python3 -c '...连接并打印 banner...'
==============================================================
  EVERYTHING-IS-WRONG // CRASH RECOVERY CONSOLE
==============================================================
One operator crash image is quarantined.
A preauth recovery note is available (NOTES).
Commands: HELP | NOTES | RECOVER <phrase> | QUIT
--------------------------------------------------------------
<<END>>
```

`NOTES` 给出释放口令的推导规则：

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

控制台标题是 `EVERYTHING-IS-WRONG`，因此口令是 `everything-is-wrong`。发送后
服务器先回一行 `SEND <size>`，随后是不带任何封装的 xz 数据流：

```python
tls.sendall(b"RECOVER everything-is-wrong\n")
line = recv_line(tls)                # b'SEND 3727604\n'
size = int(line.split()[1])
data = b''
while len(data) < size:
    data += tls.recv(min(1 << 20, size - len(data)))
open("core.xz", "wb").write(data)
```

服务端对恢复镜像有全局限速：60 秒内只允许下载一次（窗口内再次请求返回
`RATE LIMIT`）。所以只下载一次并保留压缩包。

---

## 2. 勘察被清洗的 core

`readelf -lW core` 显示 118 个 program header。关键的 `PT_LOAD` 段如下（非零字节
统计用只读 `mmap` + `numpy` 完成）：

| vaddr | 文件偏移 | filesz | 权限 | 非零字节 | 作用 |
|---|---|---|---|---|---|
| `0xfd000000` | `0x1a10` | `0x810000` | RW | 6,731,844 (79.6%) | **Java 堆（保留）** |
| `0xfd810000` | `0x811a10` | `0x7f0000` | R | 0 | 老年代半区（已清零） |
| `0xfe000000` | `0x1001a10` | `0x1000000` | RW | 0 | 类空间/元数据（已清零） |
| `0xff000000` | `0x2001a10` | `0x1000000` | R | 0 | class/CDS 范围（已清零） |
| `0x7f5c99e00000` | `0x32050a10` | `0xef0000` | **RWX** | 9,787,237 (62.5%) | **JIT 代码缓存（保留）** |
| 多个 `0x7f5c64…`–`0x7f5cad…` | — | 最大 `0x451000` | R/R-X | 0 | 文件映射的库/CDS（已清零） |

清洗逻辑肉眼可见：

* 可执行的 RWX 映射就是程序本体；用 `p_flags & 7 == 7` 选取（只用
  `flags & 5` 会把已清零的 r-x 库页也选进来，这是常见错误）；
* 类空间和高地址匿名映射全为 0，没有任何 `InstanceKlass`、`ConstantPool`
  或字节码残留；
* 保留的堆和代码缓存中 `CAFEBABE` 计数均为 **0**；代码缓存里也找不到
  `VaultClient` 字符串；
* 原始（未掩码）PKCS#12 的 DER 前缀 `30 82 05 91 02 01 03 30` **不存在**，
  只剩掩码后的副本。

### 2.1 线程栈被保留，用作 JIT 锚点

`NT_PRSTATUS` note 里带有每个线程的 `RSP`，包含这些 `RSP` 的栈 VMA 被保留。
对每个保留下来的栈扫描 8 字节字，凡落在 RWX 代码缓存范围内的即为“指向已编译
方法的返回地址”：

| 线程 | 栈 VMA | 指向代码缓存的返回地址数 | 命中最多目标（文件偏移） |
|---|---|---|---|
| 0 | `0x7f5cad50b000`（`filesz 0xfc000`） | 1,856 | `0xef390`(66)、`0xef4d8`(57)、`0x320f20`(36)、`0x8e8610`(33) |
| 4 | `0x7f5cacc91000`（`filesz 0xfc000`） | 176 | `0x172020`(15)、`0x171e90`(14)、`0xeba2a0`(14)、`0x1721ee`(10) |
| 其它 Java 栈 | — | 0 | — |

总计 2,032 个代码缓存指针。这些返回地址指向已编译方法，能锚定客户端代码，
也能据此遍历 HotSpot 的 `CodeBlob` 头，而不必盲扫 15.66 MB。代码缓存偏移 0 处的
第一个 `CodeBlob` 头也印证了布局：

```
06 00 00 00 00 00 00 00 01 00 00 00 00 00 00 00 ...
type=6, code_begin=0x7f5c99e00080, code_end=0x7f5c99e000c0
```

不过，种子和派生逻辑最终是靠在 RWX 映射中搜索其特征机器码形态恢复的（见下节），
这比依赖“哪些方法恰好还在栈上”更稳。

**关于反汇编的一个坑。** HotSpot C1 的对齐填充不是 `90`（NOP），而是随机垃圾字节；
用 `objdump` 线性扫描到某些 call/patch 位置后会跑飞（会看到假的 `ud0`/`test` 解码）。
必须从已知的代码起点、或已知指令的精确文件偏移开始，向外逐条读指令。

---

## 3. 从已编译的 `<clinit>` 恢复种子

`-Xcomp` 下客户端的类初始化器也被编译。它分配一个 `int[16]` 和一个 `byte[16]`
并用立即数填充。x86-64 上的形态是：

```
mov DWORD PTR [rXX+disp8], imm32   =  C7 /0  mod=01 reg=000 rm=rXX  disp8  imm32   (7 字节)
mov BYTE  PTR [rXX+disp8], imm8    =  C6 /0  mod=01 reg=000 rm=rXX  disp8  imm8    (4 字节)
```

`int[16]` 填充 = 16 条连续的 7 字节存储，`disp8` 依次为 `0x10, 0x14, …, 0x4c`；
`byte[16]` 填充 = 16 条连续的 4 字节存储，`disp8` 为 `0x10 … 0x1f`。对
`codecache.bin` 做字节模式扫描，会出现若干无关的 16 元素填充（SHA-256/JDK
表），但 `<clinit>` 的这组如下：`0x295015` 的 16-int 填充，紧跟 `0x29513d`
的 16-byte 填充，且两个分配都加载客户端的 klass：

```
int[16]  file=0x295015  va=0x7f5c9a095015   modrm=0x40
  1d 7a 42 9f 33 c8 05 6e b1 4c 88 27 e3 59 70 0a
byte[16] file=0x29513d  va=0x7f5c9a09513d   modrm=0x40
  8c 41 f2 19 6b d4 03 77 2e a9 55 ce 10 93 64 08
```

分配附近的真实反汇编（已编译的 `VaultClient::<clinit>`；后面的 `0x0f ff …`
字节是 C1 对齐垃圾，不是指令）：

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
7f5c9a095095: 44 89 53 7c             mov    DWORD PTR [rbx+0x7c],r10d ; 静态字段
7f5c9a0950b4: 48 ba 18 23 00 96 5c 7f 00 00
                                       movabs rdx,0x7f5c96002318     ; byte[]  klass
...
7f5c9a09513d: c6 40 10 8c             mov    BYTE PTR [rax+0x10],0x8c
7f5c9a095141: c6 40 11 41             mov    BYTE PTR [rax+0x11],0x41
...
7f5c9a095179: c6 40 1f 08             mov    BYTE PTR [rax+0x1f],0x08
7f5c9a09518d: 44 89 96 80 00 00 00    mov    DWORD PTR [rsi+0x80],r10d ; 静态字段
```

恢复出的常量：

```
I16[16] = {1d,7a,42,9f,33,c8,05,6e,b1,4c,88,27,e3,59,70,0a}     (int[16])
B16[16] = {8c,41,f2,19,6b,d4,03,77,2e,a9,55,ce,10,93,64,08}     (byte[16])
```

压缩 klass 值 `0x2708`（int[]）和 `0x2318`（byte[]）与第 5 节堆中两个数组对象的
klass 字段完全一致，这就把 JIT 初始化器和堆里幸存的数组对象对应起来了。

同一个缓存里还能找到已编译的 SHA-256 `int[64]` K 表连续存储
（`0x428a2f98, 0x71374491, …`，文件偏移 `0x4e6015`）——这是“客户端确实用
SHA-256”的有力旁证；但上面那组唯一的 16-int 连续填充才是种子。

---

## 4. 从 JIT 逆向派生逻辑

### 4.1 `deriveMaterial(domain)` —— 种子变换与第一次哈希

编译后的 helper 位于 VA `0x7f5c9a0d6e40`（文件偏移 `0x2d6e40`）。它的
`domain` 从 `esi` 传入，函数体为：

```
7f5c9a0d6e5b: 89 74 24 20          mov    DWORD PTR [rsp+0x20],esi     ; 保存 domain
7f5c9a0d6e5f: 48 be 58 38 03 fe 00 00 00 00
                                   movabs rsi,0xfe033858              ; "SHA-256" String oop
7f5c9a0d6e6f: e8 ...               call   MessageDigest.getInstance
...
7f5c9a0d6e90: 48 ba 50 4a 24 fe 00 00 00 00
                                   movabs rdx,0xfe244a50              ; 静态 int[16]
7f5c9a0d6e9a: 48 63 f7             movsxd rsi,edi
7f5c9a0d6e9d: 8b 5c b2 10          mov    ebx,DWORD PTR [rdx+rsi*4+0x10] ; v = I16[i]
7f5c9a0d6ea1: 48 8b d3             mov    rdx,rbx
7f5c9a0d6ea4: 83 f2 5a             xor    edx,0x5a                     ; 种子变换
7f5c9a0d6ea7: 0f be d2             movsx  edx,dl
...
7f5c9a0d6ec4: e8 ...               call   md.update(byte (v^0x5a)&0xff)
7f5c9a0d6ecc: 8b 5c 24 24          mov    ebx,DWORD PTR [rsp+0x24]
7f5c9a0d6ed0: c1 eb 08             shr    ebx,0x8                      ; 高字节
7f5c9a0d6ed3: 81 e3 ff 00 00 00    and    ebx,0xff
7f5c9a0d6ed9: 0f be db             movsx  ebx,bl
7f5c9a0d6eef: e8 ...               call   md.update(byte (v>>8)&0xff)
7f5c9a0d6f11: 83 ff 10             cmp    edi,0x10
7f5c9a0d6f14: 0f 8c 76 ff ff ff    jl     loop                          ; 16 次 -> 32 字节
7f5c9a0d6f1a: 48 ba a0 4a 24 fe 00 00 00 00
                                   movabs rdx,0xfe244aa0              ; 静态 byte[16]
7f5c9a0d6f37: e8 ...               call   md.update(B16)
7f5c9a0d6f57: e8 ...               call   dA = md.digest()
7f5c9a0d6f7f: e8 ...               call   md.reset()
7f5c9a0d6fa7: e8 ...               call   md.update(dA)
7f5c9a0d6fb4: 8b 54 24 20          mov    edx,DWORD PTR [rsp+0x20]     ; domain
7f5c9a0d6fb8: ...                  call   md.update((byte)domain)
          ...                              return md.digest()
```

即机器码表达的正是：

```
seed[32] = 对每个 v in I16：(v ^ 0x5A) & 0xFF, (v >> 8) & 0xFF
dA       = SHA-256( seed || B16 )
material(domain) = SHA-256( dA || byte(domain) )
```

helper 里内嵌的静态数组 oop（`0xfe244a50`、`0xfe244aa0`）和 `"SHA-256"` 字符串
oop（`0xfe033858`）都落在被清零的类空间范围，所以数组内容必须从 `<clinit>` 的
立即数恢复，原语只能靠调用结构判定。本构建里种子值都小于 256，因此高字节
`update(0x00)`；指令序列仍是通用的双字节变换。

### 4.2 `deriveTagged(domain, tag)` 与四组 (domain, tag)

编译后的通用包装函数位于 VA `0x7f5c9a3163e0`：

```
7f5c9a3163ff: 89 54 24 68       mov  DWORD PTR [rsp+0x68],edx   ; 保存 tag
7f5c9a316407: e8 34 0a dc ff    call deriveMaterial             ; domain 在 esi
...                             MessageDigest.getInstance("SHA-256")
7f5c9a316483: 8b 54 24 68       mov  edx,DWORD PTR [rsp+0x68]   ; tag
...                             md.update(dA); md.update((byte)tag); return md.digest()
```

即 `tagged(d,t) = SHA-256( material(d) || byte(t) )`。线上代码缓存中有四个调用点，
其立即数如下：

| 用途 | deriveMaterial domain | tag 立即数 | 调用点（文件 / VA） |
|---|---|---|---|
| PKCS#12 密码 | `esi = 1` @ 文件 `0x514512` | `edx = 0x50` @ 文件 `0x514517` | 包装函数调用 文件 `0x51451f`，VA `0x7f5c9a31451f` |
| JAR 掩码（未用，JAR 已清洗） | `esi = 2` @ 文件 `0x29997a`，VA `0x7f5c9a09997a` | `edx = 0x4a` @ 文件 `0x2999d4`，VA `0x7f5c9a0999d4` | 调用 文件 `0x29997f`，VA `0x7f5c9a09997f` |
| PKCS#12 掩码 | `esi = 3` @ 文件 `0x51406f`，VA `0x7f5c9a31406f` | `edx = 0x4b` @ 文件 `0x5140fe`，VA `0x7f5c9a3140fe` | 调用 文件 `0x514077`，VA `0x7f5c9a314077` |
| **flag / HMAC client_secret** | `esi = 4` @ 文件 `0xed36ff`，VA `0x7f5c9acd36ff` | `edx = 0x46` @ 文件 `0xed378e`，VA `0x7f5c9acd378e` | 调用 文件 `0xed3707`，VA `0x7f5c9acd3707` |

示例——已编译 `proof()` 里的 flag 对：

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

示例——PKCS#12 掩码对（就在同一条方法里，随后还会做解掩码）：

```
7f5c9a31406f: be 03 00 00 00       mov    esi,0x3            ; domain 3
7f5c9a314077: e8 c4 2d dc ff       call   deriveMaterial
...
7f5c9a3140fe: ba 4b 00 00 00       mov    edx,0x4b           ; tag 'K'
```

示例——密码对，紧跟在掩码 XOR 循环和掩码清零（`Arrays.fill(mask,0)`）之后：

```
7f5c9a3144ee: be 00 00 00 00       mov    esi,0x0
7f5c9a3144f8: ... 对掩码做清零循环 ...
7f5c9a314512: be 01 00 00 00       mov    esi,0x1            ; domain 1
7f5c9a314517: ba 50 00 00 00       mov    edx,0x50           ; tag 'P'
7f5c9a31451f: e8 bc 1e 00 00       call   deriveTagged 包装函数
```

### 4.3 最终派生链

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
JAR mask       = SHA-256(material(2) || 0x4A)   （未用：self-JAR 已被清洗）
               = 5e5ad5a7097e97cfda3a5c99ed7eb8cf8f639d7dfee27824729a6eca9a92e488
client_secret  = SHA-256(material(4) || 0x46)
               = 0aad343347452d316e1cda22c0f424b013c4e21945cb12f03369c1911794c316
```

---

## 5. Java 堆：种子数组与掩码 PKCS#12

本 JVM 中 Java 数组布局为 `[mark(8)][narrow klass(4)][length(4)][data…]`，数据从
header+0x10 开始。保留下来的堆（`0xfd000000`…）里有：

| 对象 | 数据 VA | header VA | mark | klass | 长度 | 数据 |
|---|---|---|---|---|---|---|
| `int[16]` 种子 | `0xfd797048` | `0xfd797038` | `0x00000000fe24e97b` | `0x2708` | 16 | `1d000000 7a000000 42000000 9f000000 …` |
| `byte[16]` 盐 | `0xfd797098` | `0xfd797088` | `0x00000000fe24e9cb` | `0x2318` | 16 | `8c41f219 6bd40377 2ea955ce 10936408` |
| 掩码 PKCS#12 | `0xfd79ee00` | `0xfd79edf0` | `0x00000000fe27839b` | `0x2318` | **1429** | 掩码后的 DER |

两个结构性检查把它们和已编译 `<clinit>` 绑定：

* klass 字段 `0x2708` / `0x2318` 正好是 `0x7f5c9a094f8c` / `0x7f5c9a0950b4`
  处 `movabs` 加载的压缩 klass 值；
* `0xfd797048 + 0x40 = 0xfd797088`——`int[16]` 数据加 64 字节数据后恰好是盐数组
  的 header，说明两个分配紧挨着。

堆里还留着 **dump 之前的 staging 会话**。搜索 `session    : ` 可在 VA
`0xfd684a8d` 找到 staging vault 菜单的 session 行：

```
identity   : CN=alice
session    : 462a0f662136c4aa
...
FLAG <proof>  retrieve the flag; proof = HMAC-SHA256(client_secret, session)
```

旁边还有 staging 的回复文本 `STAGING: flag request logged.`。这正是入口脚本在
dump 前发的那次 `FLAG`：staging vault 拒绝了它，但客户端已经完成了密钥派生并执行
了 `proof()`，于是 `-Xcomp` 在 gdb 于下一次 stdin read 触发 dump 之前，就把 HMAC
路径编译进了代码缓存（见 7.2 节）。

### 5.1 后置堆清洗确实生效

staging `FLAG` 之后，客户端做了四轮填充 `0x5A` 的分配并穿插 GC。在本线上 core 中
搜索这些敏感中间值，结果全是 **0 命中**：

| 搜索目标 | 结果 |
|---|---|
| `client_secret` = `0aad3433…c316` | 未找到 |
| `dA` = `88139f93…a68a` | 未找到 |
| `dB` = `65bb3545…d572` | 未找到 |
| HMAC ipad `(K^0x36) || 0x36*32` | 未找到 |
| HMAC opad `(K^0x5c) || 0x5c*32` | 未找到 |
| 已发送的 `FLAG <proof>` 文本 / proof 十六进制 | 未找到 |

种子数组、盐和掩码 PKCS#12 都还在；HMAC 密钥副本和 KDF 中间值都不在。这正是
为什么密钥必须从 JIT 机器码 + 堆内种子重新派生，而不能指望读堆里的残留缓冲。

---

## 6. 解掩码并解锁 keystore

keystore 掩码是 32 字节的 `tagged(3,0x4B)`，按周期异或
（`data[i] ^ mask[i % 32]`）。掩码后的 DER 以 `0x30 ^ bd = 0x8d`、
`0x82 ^ 17 = 0x95` 开头。于是在保留堆中搜索两字节 needle `8d 95`，解掩码前
22 字节，只有满足 PKCS#12 形状的候选才接受：

```
30 82 ?? ?? 02 01 03 30 82 ?? ?? 06 09 2A 86 48 86 F7 0D 01 07 01
```

恰好只有一个候选，位于文件偏移 `0x79ee00` / VA `0xfd79ee00`。解掩码后的前缀：

```
30 82 05 91 02 01 03 30 82 05 47 06 09 2a 86 48 86 f7 0d 01 07 01
```

DER 长度 `0x0591`，总长 4 + 0x0591 = **1429 字节**。用 32 字节循环掩码解整个
blob，写出 `client.p12`，再用派生密码解锁：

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

这是一把 EC P-256 密钥，别名是看起来无意义的 `k9`。OpenSSL 的 MAC 校验通过，
是对整条 JIT 链的第一次强验证：密码等于
`base64url_nopad(tagged(1,0x50))[:24]`，掩码等于 `tagged(3,0x4B)`。

---

## 7. mTLS 连接 vault 与 HMAC 证明门

### 7.1 菜单与门

用 `client.pem` 连接后进入已认证的 vault REPL：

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

只拿到证书仅能进入菜单。直接发送 `FLAG` 会得到：

```
ERROR: FLAG <proof> required; proof = HMAC-SHA256(client_secret, session)
<<END>>
```

session 是每次 TLS 连接新生成的 16 个十六进制字符 nonce；`FLAG` 检查有全局限速，
每秒最多一次。

### 7.2 已编译 `proof()` 的 HMAC 构造

`proof()` 在 dump 之前已被编译，位于 VA `0x7f5c9acd36e0`（文件偏移 `0xed36e0`）：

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
                                   movabs rsi,0xfe1ee020            ; 静态 session 槽
7f5c9acd38fa: 8b 76 78             mov    esi,DWORD PTR [rsi+0x78]  ; session String
...
7f5c9acd3927: e8 d4 94 2d ff       call   String.getBytes(charset)
7f5c9acd394f: e8 8c 0e 00 00       call   0x7f5c9acd47e0            ; HMAC helper
```

位于 VA `0x7f5c9acd47e0` 的 HMAC helper 先检查 Mac 已初始化（被清零的
`"MAC not initialized"` oop `0xfe224568`），然后执行：

```
7f5c9acd485f: e8 ...   call   Mac.update(byte[])      ; 0x7f5c9a541600
7f5c9acd4877: e8 ...   call   Mac.doFinal()           ; 0x7f5c9a543500
```

调用方随后把 32 字节摘要十六进制编码。session 文本按 **菜单上显示的 ASCII 字符**
消费（例如本 core 中看到的 16 字节 `462a0f662136c4aa`，或线上 session
`adac5aa4a4dfad9b`），而不是解码后的 8 字节。

算法字符串 oop（`0xfe033858`、`0xfe22ea38`）和 session 静态槽
（`0xfe1ee020`）都在被清零的类空间范围，无法从 core 直接读取；原语由已编译的
调用结构判定，并在实际运行中由服务端接受证明来最终确认。

### 7.3 线上证明与 flag

```
client_secret = 0aad343347452d316e1cda22c0f424b013c4e21945cb12f03369c1911794c316
session       = adac5aa4a4dfad9b
proof         = HMAC-SHA256(client_secret, "adac5aa4a4dfad9b")
              = 8174cf03fff2f3a1d87a2d37b6e86575c6b48a3bacf557d7a00f4a19c99ab951

FLAG 8174cf03fff2f3a1d87a2d37b6e86575c6b48a3bacf557d7a00f4a19c99ab951
XSWCTF{...}
<<END>>
```

上面的 `XSWCTF{...}` 是占位符，代表线上实例实际返回的 flag。

---

## 8. 坑与观察

* **端口。** 题目说明写的是 4433；本实例把公开监听映射到 4434。恢复控制台和
  mTLS vault 共用同一个端口。
* **ASLR/构建偏移会变。** 本文所有 VA 和文件偏移来自同一份产物。要按结构扫描：
  用 RWX `PT_LOAD` 找代码缓存；用 klass 为 `0x2708`/`0x2318`、长度为 16 的
  Java 数组头找种子/盐；用 `8d 95` 掩码前缀 + PKCS#12 形状检查找 keystore。
* **字节 vs 对象。** 堆地址是零基压缩 oop（`0xfd000000` + 抽取出的 heap 文件
  偏移）；JIT 代码里内嵌的老年代/类空间 oop（`0xfe…`）指向已清零映射，不要
  指望能读到它们引用的数组或字符串。
* **C1 对齐填充会让线性反汇编失败。** C1 用垃圾字节填充对齐；必须从已知代码
  起点/偏移开始向外解码。
* **堆清洗是故意的。** dump 后的堆里没有 K、dA、dB、ipad/opad 和已发送的证明。
  从 JIT 派生才是预期路径；暴力搜索 4 × 256 的 (domain, tag) 空间只是兜底，
  而且不必要，因为 `proof()` 里带着 `(4, 0x46)`。
* **凭据 vs 程序。** 线上 JSSE 的 EC 私钥也以 `BigInteger` limb 形式留在堆里；
  它可以用来认证，但只能进菜单。flag 门仍然需要程序派生的 HMAC 密钥。
* **限速。** 恢复镜像：60 秒一次。`FLAG` 检查：每秒一次（按服务端进程全局）。
  重试要留间隔；被限速时返回 `RATE LIMIT` / `ERROR: rate limited`。
* **flag 卫生。** staging vault 不持有 flag 且拒绝 `FLAG`；真实 flag 只在公开
  监听进程里。`FLAG` 只导出给服务端（gdb/JVM 用 `env -u FLAG` 启动），入口脚本
  若发现 core 中含 flag 就拒绝发布。dump 触发点是第二次 stdin `read`。

---

## 9. 本实例常量与偏移速查

```
core.xz                      3,727,604 字节  sha256 c5af9660…4cda53
core（原始）                 1,079,662,896 字节  sha256 42ee19b5…4ad937

堆 PT_LOAD                   vaddr 0xfd000000  off 0x1a10  filesz 0x810000  RW  非零 79.6%
JIT PT_LOAD                  vaddr 0x7f5c99e00000 off 0x32050a10 filesz 0xef0000 RWX 非零 62.5%
类空间 0xfe000000 (RW)       已清零（0x1000000）
class/CDS 0xff000000 (R)     已清零（0x1000000）
老年代 0xfd810000 (R)        已清零（0x7f0000）

CodeBlob 头 @ codecache+0：type=6，code_begin=0x7f5c99e00080

<clinit> int[16] 存储        file 0x295015  va 0x7f5c9a095015（klass 立即数 0x7f5c96002708）
<clinit> byte[16] 存储       file 0x29513d  va 0x7f5c9a09513d（klass 立即数 0x7f5c96002318）
deriveMaterial 入口          va 0x7f5c9a0d6e40（file 0x2d6e40）
deriveTagged 包装            va 0x7f5c9a3163e0（file 0x5163e0）
proof()                      va 0x7f5c9acd36e0（file 0xed36e0）
HMAC helper                  va 0x7f5c9acd47e0（file 0xed47e0）

domain/tag 调用点：
  (1,0x50) 密码       file 0x514512 / 0x514517，call 0x51451f
  (2,0x4a) JAR 掩码   file 0x29997a / 0x2999d4，call 0x29997f
  (3,0x4b) PFX 掩码   file 0x51406f / 0x5140fe，call 0x514077
  (4,0x46) flag       file 0xed36ff / 0xed378e，call 0xed3707

堆 int[16] 种子              header 0xfd797038  data 0xfd797048  klass 0x2708 len 16
堆 byte[16] 盐               header 0xfd797088  data 0xfd797098  klass 0x2318 len 16
堆掩码 PKCS#12               header 0xfd79edf0  data 0xfd79ee00  klass 0x2318 len 1429
堆内 staging 菜单            va 0xfd684a8d，session 462a0f662136c4aa
栈锚点                       thread0 0x7f5cad50b000 -> 1856 个代码指针；thread4 0x7f5cacc91000 -> 176

I16      = 1d 7a 42 9f 33 c8 05 6e b1 4c 88 27 e3 59 70 0a
B16      = 8c 41 f2 19 6b d4 03 77 2e a9 55 ce 10 93 64 08
seed     = 470020001800c500690092005f003400eb001600d2007d00b90003002a005000
dA       = 88139f9340ecc18cf3f75f900b138866db2fd58041ffcd72b957298b79fca68a
password = LrIlWZBWukwTDK-XDVp5E0QL
pfx mask = bd17e438027d26b5882497017d35d770605823ff95e5a50033e8de9d01e50d6d
secret   = 0aad343347452d316e1cda22c0f424b013c4e21945cb12f03369c1911794c316
```

---

# 附录 A —— 本实例实际使用的完整脚本

以下脚本都在工作目录中以 `python3 -I` 运行。core 保留在
`/home/user0/workspace/xswctf2026/informed_final_work/core`，脚本里写死了该目录。
整个过程不使用 Docker、不 attach 线上 JVM，除 `127.0.0.1:4434` 外不访问网络。

## A.1 `download_core.py` —— 释放并流式下载崩溃镜像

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

为什么以 `<<END>>\n` 为帧结束标记：控制台每个响应都是若干行后接 `<<END>>\n`。
`RECOVER` 之后服务器切换为原始字节流，第一行是 `SEND <n>`，所以代码先精确读一行，
再读 `n` 个原始字节。

## A.2 `extract_segments.py` —— 只抽取 8 MB 堆和 15.66 MB JIT 缓存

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

关键选择器是 `p_flags & 7 == 7`，它只匹配 RWX 代码缓存。若用 `p_flags & 5`
（读+执行）会把已清零的 `r-x` 库映射也选进来，是常见错误。整个 1.08 GB 的 core
从不会被读入 Python 对象；`mmap` 加两个小段切片即可（工作文件共 24 MB）。

## A.3 `survey.py` —— 段映射、非零统计、线程栈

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

    # NT_PRSTATUS：x86-64 elf_prstatus 的 pr_reg 位于偏移 112。
    # user_regs 顺序：r15 r14 r13 r12 rbp rbx r11 r10 r9 r8 rax rcx rdx rsi rdi
    #                 orig_rax rip cs eflags rsp ss fs_base gs_base ds es fs gs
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
    # 这里不要调用 mm.close()：基于 mmap 的 numpy 视图持有导出指针，
    # close() 会抛 BufferError。进程退出时映射自然释放。


if __name__ == "__main__":
    main()
```

它产出第 2 节的映射表，以及用于识别保留栈的每线程 `RSP`。非零计数是对 `mmap`
的视图（`np.frombuffer`）完成的，RSS 开销只有逐页级别。

## A.4 `jit_scan.py` —— 查找 `<clinit>` 种子/盐的存储序列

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
        if (modrm & 0xF8) != 0x40:          # mod=01, reg=000（mov r/m32, imm32）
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
        if (modrm & 0xF8) != 0x40:          # mod=01, reg=000（mov r/m8, imm8）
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

扫描只看结构，不知道种子值。输出中会出现若干无关的 16-int 序列（SHA-256 K 表、
JDK 内部表等），但 `0x295015`/`0x29513d` 这组“唯一一次 16-int 连续填充 + 紧随其后
的 16-byte 连续填充”就是客户端初始化器。

## A.5 `disasm_window.py` —— 带正确 VMA 的代码缓存窗口反汇编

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

VMA 调整量必须是 `BASE + 文件偏移`：如果只按 `BASE` 调整，打印出的地址会整体
偏移一个切片起点，call 目标全错。窗口要从已知指令边界开始；不要扫过 C1 填充。

## A.6 `jit_calls.py` / `jit_wrapper_calls.py` —— 找调用点及立即数

```python
#!/usr/bin/env python3
"""Find call sites into the compiled deriveMaterial helper and their immediates."""
import struct

WORK = "/home/user0/workspace/xswctf2026/informed_final_work"
BASE = 0x7F5C99E00000
data = open(f"{WORK}/codecache.bin", "rb").read()

DERIVE = 0x7F5C9A0D6E40          # deriveMaterial 入口，来自 disasm_window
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

这两个扫描产出第 4.2 节的四组 `(domain, tag)`。对 `deriveMaterial` 的直接调用
存在于 domain 2、3、4（ProGuard/JIT 在每个调用点内联了 tagged 步骤）；编译后的
通用 `deriveTagged` 包装函数（把 `edx` 存到 `[rsp+0x68]`）只被调用一次，来自
domain 1、tag `0x50`。

## A.7 `heap_scan.py` —— 种子数组、锚点、掩码 PKCS#12

```python
#!/usr/bin/env python3
"""Recover the heap seed arrays and the masked PKCS#12 from the live core."""
import base64, hashlib, struct

WORK = "/home/user0/workspace/xswctf2026/informed_final_work"
HEAP_BASE = 0xFD000000

# 来自 JIT <clinit> 的存储序列（不是来自源码树）。
I16 = [0x1D, 0x7A, 0x42, 0x9F, 0x33, 0xC8, 0x05, 0x6E,
       0xB1, 0x4C, 0x88, 0x27, 0xE3, 0x59, 0x70, 0x0A]
B16 = bytes([0x8C, 0x41, 0xF2, 0x19, 0x6B, 0xD4, 0x03, 0x77,
             0x2E, 0xA9, 0x55, 0xCE, 0x10, 0x93, 0x64, 0x08])
SEED_MASK = 0x5A          # 来自 JIT deriveMaterial：xor edx,0x5a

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

`show_hits` 的 header 解码是 `mark(8) + narrow klass(4) + length(4)`。种子数据
从 `0xfd797048` 开始；盐数据在 `0xfd797098`；PKCS#12 候选（唯一）在
`0xfd79ee00`。

## A.8 `unmask_p12.py` —— 解掩码并写出 keystore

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

随后执行：

```bash
openssl pkcs12 -in client.p12 -passin pass:"$(cat password.txt)" -noout -info
openssl pkcs12 -in client.p12 -passin pass:"$(cat password.txt)" -nodes -out client.pem
openssl x509 -in client.pem -noout -subject -issuer
```

## A.9 `get_flag.py` —— mTLS、session 证明、flag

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

            tls.sendall(b"FLAG\n")                  # 展示门会拒绝裸 FLAG
            print(recv_frame(tls).decode("utf-8", "replace"))
            time.sleep(1.3)                         # 全局 1 次/秒 FLAG 限速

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

证明对 `session.encode("ascii")` 计算——也就是菜单上打印的 16 个十六进制字符，
这正是已编译 `String.getBytes` 路径消费的内容。

## A.10 与作者侧 solver 的最终交叉验证

在通过上述流水线拿到 flag 之后，才对仓库作者侧常量做交叉比对（没有把它当作解法）：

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

全部一致；但实际求解所用数值来自上文对线上 JIT/堆的逆向恢复。
