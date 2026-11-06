# coldstart

# 题目信息

## 基本信息
- **题目名称**: coldstart
- **题目分类**: RE
- **难度等级**: Medium
- **分值**: 300分

## 题目描述

来点wasm

## 知识点

- wasm
- aes-256-cbc + pkcs#7

## 预期解

`player/` 下只有一个附件：

```text
player/attachment.zip
```

解压：

```bash
unzip player/attachment.zip -d handout
```

解压后只有一个文件：

```text
handout/index.html
```

使用 Ghidra 和 wasm 插件载入，就三个 exports

```text
check        ram:800019ee
input_ptr    ram:800020a7
memory       .memory0
```

`input_ptr` 返回线性内存中的输入缓冲区：

```c
undefined * export::input_ptr(void)
{
  return &DAT_ram_00100830;
}
```

`check` 在 `ram:800019ee`：

1. 输入长度必须等于 `0x40`，否则返回 0。
2. 从 `ram:00100830` 复制 64 字节输入。
3. 从 `ram:00100550` 和 `ram:00100560` 读取 32 字节 AES-256 key，从 `ram:00100570` 读取 16 字节 IV。
4. 对 4 个 16 字节输入块执行 AES-256-CBC；最后再加密一个 `0x10` 重复 16 次的 PKCS#7 padding 块。
5. 将得到的 `0x50` 字节密文与 `ram:00100580` 处的 80 字节常量比较，全部相等才返回 1。

本附件实际提取到的参数为：

```text
key = 398d569e8acb8a8f2b026a4680ced1d77f2e6c1a78ae24acf92e00ff5d18a070
iv  = b25091a5d2b8eb466a819c32d2290add
ct  = c0c067a55645ed304d01e24bf9e0ac431dfbe9d0d682a042d187943d86ec679c
      2551b840b77cf6cd4f5a6bcab20919e6bf4f5b6f889ab1b8603a466129747adc
      b5794727278686ebe3491453d35b127e
```

`check` 是“加密输入后比较密文”，所以直接用 key/IV 解密保存的 80 字节密文，再去掉 PKCS#7 padding，即可恢复 flag。

```bash
python3 - <<'PY'
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

key = bytes.fromhex(
    "398d569e8acb8a8f2b026a4680ced1d77f2e6c1a78ae24acf92e00ff5d18a070"
)
iv = bytes.fromhex("b25091a5d2b8eb466a819c32d2290add")
ct = bytes.fromhex(
    "c0c067a55645ed304d01e24bf9e0ac431dfbe9d0d682a042d187943d86ec679c"
    "2551b840b77cf6cd4f5a6bcab20919e6bf4f5b6f889ab1b8603a466129747adc"
    "b5794727278686ebe3491453d35b127e"
)

dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
padded = dec.update(ct) + dec.finalize()
pad = padded[-1]
assert 1 <= pad <= 16 and padded[-pad:] == bytes([pad]) * pad
print(padded[:-pad].decode())
PY
```

输出：

```text
flag{r3v3rs1ng_rust_w4sm_1s_fun_F09IiWsRVqJMf7MPV0GlaN1Sdyc1yK2}
```

## Flag

`flag{r3v3rs1ng_rust_w4sm_1s_fun_F09IiWsRVqJMf7MPV0GlaN1Sdyc1yK2}`
