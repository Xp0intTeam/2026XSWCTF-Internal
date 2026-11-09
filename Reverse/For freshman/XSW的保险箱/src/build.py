#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
jssafe 构建脚本:src/safe.dev.html -> ../player/safe.html

用法:
    python build.py          (任意 cwd 均可,路径基于本文件)

流程:
  1. 读入明文源码,提取 <script> 正文;
  2. FLAG 逐字符 XOR KEY 生成密文表,替换 __TABLE__ 占位符(明文 flag 不落盘);
  3. 简易 tokenizer 扫描 JS(源码遵循"可混淆子集",约束见 safe.dev.html 头部注释);
  4. 混淆:
     a. 字符串全部收进数组 _0x5f3e(逐字符 \\xNN / \\uNNNN 转义),
        数组再被一个 obfuscator.io 风格的 IIFE 旋转 ROT 次;
     b. 取值统一走 _0x4b1d(0x1c8 + ...) 调用(索引偏移 BASE);
     c. 声明的变量/函数/参数重命名为 _0x + md5(name)[:4](确定性,构建可复现);
     d. 数字字面量全部转 0x 十六进制;注释全删;正文压成一行;
  5. 回写 player/safe.html 并自检(flag 明文不得出现在产物任何位置)。
"""

import base64
import hashlib
import re
import sys
from pathlib import Path

# ------------------------- 配置 -------------------------
FLAG = 'XSWCTF{h3ll0_j4v4scr1pt_w0rld}'         # 开锁密码,密码本身即 flag
KEY = 'JavaScriptKey'                           # 循环 XOR key(自报家门,降低认 key 难度)
FAKE_B64 = 'WFNXQ1RGe3RoMXNfMXNfNF9mNGtlX2tleX0='   # 假钥匙,须与 safe.dev.html 中一致

ARRAY_NAME = '_0x5f3e'   # 字符串数组名
GETTER_NAME = '_0x4b1d'  # 取值函数名
ROT = 0x1a3              # 数组旋转次数(419)
BASE = 0x1c8             # 取值函数索引偏移(456)

# 混淆器自己发射的名字,不得与重命名结果冲突
RESERVED = {ARRAY_NAME, GETTER_NAME, '_0x2c81', '_0x4e09', '_0x1b2c', '_0x3d4e', '_0x1a2b'}
# 浏览器/宿主内建的裸标识符,不参与重命名
BUILTIN = {'document', 'window', 'performance', 'setInterval', 'setTimeout',
           'console', 'atob', 'btoa', 'String', 'Math', 'Date'}
# 关键字与字面量(不会被声明,自然不参与重命名)
KEYWORDS = {'var', 'function', 'return', 'if', 'else', 'for', 'while', 'break',
            'continue', 'new', 'this', 'typeof', 'delete', 'in', 'instanceof',
            'true', 'false', 'null', 'undefined', 'debugger'}


class BuildError(Exception):
    pass


# ------------------------- tokenizer -------------------------
NUM_RE = re.compile(r'0[xX][0-9a-fA-F]+|\d+')
IDENT_RE = re.compile(r'[A-Za-z_$][A-Za-z0-9_$]*')


def tokenize(js):
    """把 JS 切成 (kind, text) 序列,kind: comment/string/number/ident/punct。

    依赖"可混淆子集":字符串只单引号且无转义;数字只有非负整数;
    除号不存在,因此所有 / 都按注释处理。"""
    toks = []
    i, n = 0, len(js)
    while i < n:
        c = js[i]
        if c in ' \t\r\n':
            i += 1
            continue
        if js.startswith('//', i):
            j = js.find('\n', i)
            j = n if j < 0 else j
            toks.append(('comment', js[i:j]))
            i = j
            continue
        if js.startswith('/*', i):
            j = js.find('*/', i + 2)
            if j < 0:
                raise BuildError('未闭合的块注释')
            toks.append(('comment', js[i:j + 2]))
            i = j + 2
            continue
        if c == "'":
            j = js.find("'", i + 1)
            if j < 0:
                raise BuildError('未闭合的字符串: %s' % js[i:i + 40])
            if '\\' in js[i:j + 1]:
                raise BuildError('字符串含反斜杠,可混淆子集不允许: %s' % js[i:j + 1])
            toks.append(('string', js[i:j + 1]))
            i = j + 1
            continue
        if c.isdigit():
            m = NUM_RE.match(js, i)
            toks.append(('number', m.group(0)))
            i = m.end()
            continue
        m = IDENT_RE.match(js, i)
        if m:
            toks.append(('ident', m.group(0)))
            i = m.end()
            continue
        toks.append(('punct', c))
        i += 1
    return toks


def next_sig(toks, j):
    """toks[j] 之后第一个非注释 token 的下标。"""
    while j < len(toks) and toks[j][0] == 'comment':
        j += 1
    return j


def collect_declared(toks):
    """收集全部声明:var 名、function 名、形参(可混淆子集保证结构简单)。"""
    declared = set()
    i = 0
    while i < len(toks):
        kind, text = toks[i]
        if kind == 'ident' and text == 'var':
            j = next_sig(toks, i + 1)
            if j >= len(toks) or toks[j][0] != 'ident':
                raise BuildError('var 后面不是标识符')
            declared.add(toks[j][1])
        elif kind == 'ident' and text == 'function':
            j = next_sig(toks, i + 1)
            if j >= len(toks) or toks[j][0] != 'ident':
                raise BuildError('function 必须有名字(可混淆子集不允许匿名函数)')
            declared.add(toks[j][1])
            j = next_sig(toks, j + 1)
            if j >= len(toks) or toks[j] != ('punct', '('):
                raise BuildError('function 名字后必须是 (')
            depth = 0
            k = j
            while k < len(toks):
                if toks[k][0] == 'punct':
                    if toks[k][1] == '(':
                        depth += 1
                    elif toks[k][1] == ')':
                        depth -= 1
                        if depth == 0:
                            break
                elif toks[k][0] == 'ident':
                    declared.add(toks[k][1])
                k += 1
            if k >= len(toks):
                raise BuildError('参数列表括号不匹配')
        i += 1
    return declared


# ------------------------- 混淆 -------------------------
def esc(s):
    """字符串逐字符转义成 \\xNN / \\uNNNN。"""
    out = []
    for ch in s:
        o = ord(ch)
        out.append('\\x%02x' % o if o < 0x80 else '\\u%04x' % o)
    return ''.join(out)


def make_rename(declared):
    """确定性重命名:_0x + md5(name)[:4],冲突时延长,保证可复现构建。"""
    rename = {}
    used = set(RESERVED)
    for name in sorted(declared):
        seed = name
        cand = '_0x' + hashlib.md5(seed.encode('utf-8')).hexdigest()[:4]
        while cand in used:
            seed = seed + cand
            cand = '_0x' + hashlib.md5(seed.encode('utf-8')).hexdigest()[:4]
        used.add(cand)
        rename[name] = cand
    return rename


def main():
    here = Path(__file__).resolve().parent
    dev = (here / 'safe.dev.html').read_text(encoding='utf-8')

    m = re.search(r'<script>\n?([\s\S]*?)\n?</script>', dev)
    if not m:
        raise BuildError('找不到 <script> 块')
    body = m.group(1)

    # 1) 生成密文表并替换占位符(注释里的 __TABLE__ 也会被换掉,反正会被删)
    table = [ord(ch) ^ ord(KEY[i % len(KEY)]) for i, ch in enumerate(FLAG)]
    table_src = ', '.join('0x%02x' % b for b in table)
    if '__TABLE__' not in body:
        raise BuildError('找不到 __TABLE__ 占位符')
    body = body.replace('__TABLE__', table_src)

    # 2) token 化 + 收集声明
    toks = tokenize(body)
    declared = collect_declared(toks)
    clash = declared & (BUILTIN | KEYWORDS)
    if clash:
        raise BuildError('声明名与内建/关键字冲突: %s' % clash)

    # 3) 收集字符串(按首次出现顺序去重)并分配取值索引
    strings = []
    index_of = {}
    for kind, text in toks:
        if kind == 'string':
            val = text[1:-1]
            if val not in index_of:
                index_of[val] = len(strings)
                strings.append(val)
    n = len(strings)

    # 4) 重命名表
    rename = make_rename(declared)

    # 5) 逐 token 重写正文
    warnings = []

    def ends_word(s):
        return bool(re.search(r'[A-Za-z0-9_$]$', s))

    def starts_word(s):
        return bool(re.match(r'[A-Za-z0-9_$]', s))

    parts = []
    prev_text = None
    prev_sig = None
    for kind, text in toks:
        if kind == 'comment':
            continue
        if kind == 'string':
            val = text[1:-1]
            new = '%s(0x%x)' % (GETTER_NAME, BASE + (index_of[val] - ROT) % n)
        elif kind == 'number':
            new = '0x%x' % int(text, 0)
        elif kind == 'ident':
            if prev_sig is not None and prev_sig == ('punct', '.'):
                new = text  # 属性名,不动
            elif text in rename:
                new = rename[text]
            else:
                new = text  # 关键字/内建,不动
                if text not in BUILTIN and text not in KEYWORDS:
                    warnings.append('未声明的裸标识符(请人工确认是不是漏了内建): %s' % text)
        else:
            new = text
        if prev_text is not None and ends_word(prev_text) and starts_word(new):
            parts.append(' ')
        parts.append(new)
        prev_text = new
        prev_sig = (kind, text)
    body_line = ''.join(parts)

    # 6) 前缀:字符串数组 + 旋转 IIFE + 取值函数
    array_src = ', '.join("'%s'" % esc(s) for s in strings)
    prefix = (
        'var %s = [%s];\n'
        '(function (_0x2c81, _0x4e09) {\n'
        '  var _0x1b2c = function (_0x3d4e) {\n'
        '    while (--_0x3d4e) {\n'
        "      _0x2c81['push'](_0x2c81['shift']());\n"
        '    }\n'
        '  };\n'
        '  _0x1b2c(++_0x4e09);\n'
        '}(%s, 0x%x));\n'
        'function %s (_0x1a2b) {\n'
        '  _0x1a2b = _0x1a2b - 0x%x;\n'
        '  return %s[_0x1a2b];\n'
        '}\n'
    ) % (ARRAY_NAME, array_src, ARRAY_NAME, ROT, GETTER_NAME, BASE, ARRAY_NAME)
    script = prefix + body_line + '\n'

    # 7) 结构自检:独立模拟 JS 的旋转,验证每个取值索引都能命中
    rot = list(strings)
    for _ in range(ROT):
        rot.append(rot.pop(0))
    for val, k in index_of.items():
        callidx = BASE + (k - ROT) % n
        if not (BASE <= callidx < BASE + n) or rot[callidx - BASE] != val:
            raise BuildError('索引映射自检失败: %r' % val)

    # 8) 回写 player/safe.html(repl 用函数,避免反斜杠被当转义吃掉)
    player = re.sub(r'(<script>)[\s\S]*(</script>)',
                    lambda mo: mo.group(1) + '\n' + script + mo.group(2),
                    dev)
    out_dir = here.parent / 'player'
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / 'safe.html'
    out_path.write_text(player, encoding='utf-8', newline='\n')

    # 9) 泄露自检
    if FLAG in player:
        raise BuildError('明文 flag 泄露在产物中!')
    if KEY in script:
        raise BuildError('XOR key 明文泄露在产物中!')
    for name in declared:
        if re.search(r'\b%s\b' % re.escape(name), body_line):
            raise BuildError('标识符 %s 未被重命名干净' % name)
    fake = base64.b64decode(FAKE_B64).decode('ascii')
    if fake == FLAG or not fake.startswith('XSWCTF{'):
        raise BuildError('假钥匙配置有误: %r' % fake)
    if FAKE_B64 not in strings:
        raise BuildError('build.py 的 FAKE_B64 与 safe.dev.html 里的假钥匙不一致(两处须同步)')

    # 10) 报告
    print('[+] 字符串数组: %d 项(旋转 0x%x 次,索引偏移 0x%x)' % (n, ROT, BASE))
    print('[+] 重命名标识符: %d 个' % len(rename))
    for w in warnings:
        print('[!] %s' % w)
    print('[+] 密文表(供 exp.py 使用):')
    print('TABLE = [')
    for i in range(0, len(table), 8):
        print('    ' + ', '.join('0x%02x' % b for b in table[i:i + 8]) + ',')
    print(']')
    print('[+] 输出: %s (%d bytes)' % (out_path, out_path.stat().st_size))


if __name__ == '__main__':
    try:
        main()
    except BuildError as e:
        sys.exit('[build 失败] %s' % e)
