# Dot go!

# 题目信息

## 基本信息
- **题目名称**: Dot go!
- **题目分类**: RE
- **题目附件**: `player/DotGoCTF.apk`

## 题目描述

终点就在那里。

## 预期解

1. **解密资源**
    APK 用 Godot 的 sparse PCK 加密导出，脚本和资源全是 AES-256-CFB 密文。Godot 的 PCK 密钥是编译进引擎的 `script_encryption_key`（`libgodot_android.so` 的 `.data` 里一段 32 字节）。用滑动窗口拿每个 32 字节当候选密钥解目录首块、看是否能解出文件路径，就能把它扫出来。之后用 Godot RE Tools 把 `.gdc` 反编译回 GDScript。

2. **找到入口**
    `ChallengeDialog.gd` 提交时调用原生类 `ChallengeGuard` 的 `check_flag`；只有分数 ≥ 999999 才会弹出输入框并进入校验（这个门槛只是游戏氛围，不是保密边界）。

3. **看原生层**
    `libchallenge.so` 里 `check_flag` 在分数达标后，用 AES-256-CBC 解密一段 2960 字节的 payload，写进 `memfd` 后 `mmap` 成可执行内存直接调用——校验逻辑是一段加密的 shellcode。

4. **解出 flag**
    payload 是标准的 AES-256-CBC 加密校验：检查输入是 38 字节的 `flag{...}`，取中间 32 个字符做 `AES-256-CBC-Encrypt`，与硬编码的 32 字节密文比较。需要的信息都在 payload 里：key 的前半段混在首轮白化常量里（和 IV 异或在一起），后半段就是轮密钥表的第一个 16 字节，轮密钥表是标准 AES-256 扩展，目标密文在比较处。

    提取参数直接解：

    ```text
    key = ed52802c0383a7fa9176161d627bc9a781f7e330e01a16d66cfea5021f3a143d
    iv  = f6b6de5b58071d307d782c5ef281ba64
    C   = 5d2153c6036c10a99f2b06d716b090c69498acfbd9d221a7333be462287f42af
    ```

    ```python
    from Crypto.Cipher import AES
    AES.new(key, AES.MODE_CBC, iv).decrypt(C)
    # -> b'3nd_1$_Unr34ch4813_R34d_7h3_C0d3'
    ```

### Flag

```
flag{3nd_1$_Unr34ch4813_R34d_7h3_C0d3}
```