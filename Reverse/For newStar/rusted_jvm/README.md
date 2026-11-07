# rusted_jvm

## 题目信息

- **题目名称**: rusted_jvm
- **题目分类**: RE
- **难度等级**: Medium

## 题目描述

万物均可以是 JVM 语言

## 知识点

Rust（？）、ChaCha20、ARX

## 静态解

1. 附件一个zip套jar

2. 只反编译重要的，因为全部反编译会让vf原地爆炸：

```bash
java -jar vineflower-1.12.0.jar --only=rusted_jvm --folder challenge vf_out
```

3. 打开 `vf_out/rusted_jvm/rusted_jvm.java`。backend 会把 `Check::check`
   单态化成主类里的 `check$<hash>(SliceView)`；Vineflower 能看到完整逻辑：

```java
byte[] d0 = derive(seed64, (byte) 0);
byte[] d1 = derive(seed64, (byte) 1);

for (i = 0; i < 16; i++) constant[i] ^= d0[i];
for (i = 0; i < 32; i++) key[i]      ^= d0[i + 16];
for (i = 0; i < 8;  i++) nonce[i]    ^= d0[i + 48];
for (i = 0; i < 64; i++) target[i]   ^= d1[i] ^ key[i % 32];

byte[] ks = block(constant, key, nonce, 0L);
```

所以 `flag[i] = ks[i] ^ target[i]`。

4. 读 `derive`（`expand$<hash>$relative`）和 `block$<hash>`：

- `derive`：64 字节 seed → 16 个 LE u32；domain 注入
  `s[0] ^= d*0x9E3779B9`、`s[5] ^= d*0x85EBCA6B`、`s[10] ^= d`；
  6 轮 ARX ，输出 LE32。
- `block`：ChaCha20 原始布局（constant 0..4、key 4..12、64-bit counter
  12/13、8-byte nonce 14/15），10 double rounds，最后 feed-forward。

5. 取常量：16/8 字节数组在 `check` 里是 `new byte[]{...}`；32/64 字节和 seed
   由 `MemoryBytes.fillConstant(buf, 0, "...")` 写入。该函数语义是
   `buf[off + i] = (byte) str.charAt(i)`；字符串是 Java String，一个 char
   对应一个字节。`javap` 对非 ASCII 字符的显示不精确，可靠做法是解析 class
   constant pool 的 modified UTF-8（或直接和产物方法对比）。

6. 解掩码并用 ChaCha20 原始布局解密：

```
const  = MASKED_CONST  ^ pad0[0..16]
key    = MASKED_KEY    ^ pad0[16..48]
nonce  = MASKED_NONCE  ^ pad0[48..56]
target = MASKED_TARGET ^ pad1 ^ key[i%32]
flag   = chacha20_xor(target, key, nonce, const)   # counter=0
```

## 动态解：抄点近路

产物里的 `derive`、`block$<hash>`、`check$<hash>` 都是 `public static`，可以
直接调用，不必重新实现 ARX/ChaCha。先从 Vineflower 输出或
`javap -p challenge/rusted_jvm/rusted_jvm.class` 拿到：

- `SEED`（64 字节）和四个掩码数组（16/32/8/64 字节）；
- `block$<hash>` 的实际方法名（每次构建可能不同）。

```java
import rusted_jvm.rusted_jvm;
import org.rustlang.runtime.SliceView;
import java.nio.charset.StandardCharsets;

public class Solver {
    static byte[] b(int[] v) {
        byte[] out = new byte[v.length];
        for (int i = 0; i < v.length; i++) out[i] = (byte) v[i];
        return out;
    }
    static SliceView sv(byte[] v) { return new SliceView(v, 0, v.length); }

    static int[] SEED          = { /* 64 bytes  */ };
    static int[] MASKED_CONST  = { /* 16 bytes  */ };
    static int[] MASKED_KEY    = { /* 32 bytes  */ };
    static int[] MASKED_NONCE  = { /* 8 bytes   */ };
    static int[] MASKED_TARGET = { /* 64 bytes  */ };

    public static void main(String[] args) {
        byte[] d0 = rusted_jvm.derive(sv(b(SEED)), (byte) 0);
        byte[] d1 = rusted_jvm.derive(sv(b(SEED)), (byte) 1);

        byte[] c = b(MASKED_CONST), k = b(MASKED_KEY);
        byte[] n = b(MASKED_NONCE), t = b(MASKED_TARGET);
        for (int i = 0; i < 16; i++) c[i] ^= d0[i];
        for (int i = 0; i < 32; i++) k[i] ^= d0[16 + i];
        for (int i = 0; i < 8;  i++) n[i] ^= d0[48 + i];
        for (int i = 0; i < 64; i++) t[i] ^= (byte) (d1[i] ^ k[i % 32]);

        byte[] ks = rusted_jvm.block$b19f85af941276a1(
                sv(c), sv(k), sv(n), 0L);

        byte[] flag = new byte[64];
        for (int i = 0; i < 64; i++) flag[i] = (byte) (ks[i] ^ t[i]);
        System.out.println(new String(flag, StandardCharsets.ISO_8859_1));
    }
}
```

`challenge` 是解压后的 jar：

```bash
javac -cp challenge Solver.java
java -cp .:challenge Solver
```
