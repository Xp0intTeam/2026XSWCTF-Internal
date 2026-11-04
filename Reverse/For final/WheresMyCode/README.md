# Where's my code

# 题目信息

## 基本信息
- **题目名称**: Where's my code
- **题目分类**: RE

## 题目描述

push push push push ... push push push push ret

## 知识点

return oriented programming、异或

## 预期解

先 `file` 一下：

```
$ file challenge
challenge: ELF 64-bit LSB executable, x86-64, version 1 (SYSV), statically linked, BuildID[sha1]=5ca8bfda9bbca35af5309fd9ff283376295ff200, stripped
```

`statically linked` + `stripped`：静态链接、没有 libc、也没有符号。

从 ELF header 里的入口点（`readelf -h` 的 `Entry point address`，这里是 `0x40103a`）进去：

```
  40103a  PUSH  0x401019
  40103f  PUSH  0x3c
  401041  PUSH  0x401000
  ...
  4015cd  PUSH  0x401000
  4015d2  RET
```

没有一个 `call`、没有一个跳转，全都是 `push`，唯一的 `ret` 在最后一行。

### 一堆 gadget

```
0x401000: pop rax; ret
0x401002: pop rdi; ret
0x401004: pop rsi; ret
0x401006: pop rdx; ret
0x401008: pop r8; ret
0x40100b: pop r9; ret
0x40100e: pop r10; ret
0x401011: pop r11; ret
0x401014: pop rcx; ret
0x401016: xor eax,eax; ret
0x401019: syscall; ret
0x40101c: xor al, byte ptr [rsi]; ret
0x40101f: xor al, cl; ret
0x401022: or byte ptr [r8], al; ret
0x401026: cmp byte ptr [r10], 0; ret
0x40102b: cmovne rsi, r8; ret
0x401030: cmovne edx, r9d; ret
0x401035: cmove edi, r11d; ret
```

### main 那一坨东西

按执行顺序摊开，开头一次 `write`、中间 32 个一模一样的块、最后一段 `cmov` 输出。

1. 开头 `write(1, "flag: ", 6)`，顺手把后面循环要用的放进寄存器：

```
pop rax,1
pop rdi,1
pop rsi,&"flag: "
pop rdx,6
syscall                write(1, "flag: ", 6)
pop rdi,0
pop rsi,&input
pop rdx,1
pop r8,&wrong          rdi=stdin, rsi/r8=缓冲区
```

后面的 32 个块就靠这几个寄存器不再改动：`rdi=0`（stdin）、`rsi=&input`、`rdx=1`、`r8=&wrong`。

2. 中间 32 个块每个块处理一个字节：

```
xor eax,eax     rax = 0（SYS_read）
syscall         read(0, input, 1)，就读一个字节
pop rax         把下面那格弹进 al（key）
key[i % 8]      数据
pop rcx         把下面那格弹进 cl（cipher）
cipher[i]       数据
xor al,[rsi]    al ^= input
xor al,cl       al ^= cipher[i]：对上了就是 0
or [r8],al      wrong |= al，粘性
```

注意密文和 key 是在栈上的，一个字节一个槽。全程就是把同一个块抄了 32 遍。

3. 输出用 `cmov` 选：

```
pop r10,&wrong
pop rdi,1
pop rsi,"correct\n"
pop rdx,8
pop r8,"try again\n"
pop r9,10
cmp byte [r10],0
cmovne rsi,r8          有对不上的就换成 "try again\n"
cmovne edx,r9d         长度跟着换
pop rax,1
syscall                write(1, rsi, rdx)
pop r11,0
pop rdi,1
cmp byte [r10],0       再比一次：上面那次 syscall 会把标志位冲掉
cmove edi,r11d         全对就退出码 0
pop rax,60
syscall                exit
```

这一大块等价成 C 就是：

```c
write(1, "flag: ", 6);
for (i = 0; i < 32; i ++) {
    read(0, input, 1);
    wrong |= (key[i % 8] ^ input) ^ cipher[i];
}
puts(wrong ? "try again" : "correct");
```

### 动态解

两个 `pop` 已经把这一块的 key 和 cipher 弹进了 `al`/`cl`，所以每个块执行到 `xor al,[rsi]` 时，这两个数据就在寄存器里躺着：

直接让 gdb 把 `$al ^ $cl` 打成字符：

```
(gdb) break *0x40101c
(gdb) commands
Type commands for breakpoint(s) 1, one per line.
End with a line saying just "end".
>silent
>printf "%c", ($al ^ $cl)
>c
>end
(gdb) r < /dev/null
Starting program: challenge < /dev/null
flag: flag{OFmzhcAEky4NKBvbgrUx3rd4uH}try again
[Inferior 1 (process 46370) exited with code 01]
(gdb) q
```

## Flag

`flag{OFmzhcAEky4NKBvbgrUx3rd4uH}`

