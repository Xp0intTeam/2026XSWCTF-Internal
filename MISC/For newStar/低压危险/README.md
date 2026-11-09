题目名称：低压危险

题目类型：MISC

**题目难度：**中等

出题人：comyugetsu

考点：gif全局调色板的LSB隐写+gif魔数

描述： 把flag变成二进制串藏在gif全局调色板中每个颜色分量字节的最低有效位

flag：静态

Writeup：
把8number.txt恢复成8number.zip，然后八位密码爆破，得到flag.txt，用hex查看器打开，发现文件头是47 49 46 38 39 61（GIF89a）,所以把后缀改成.gif,之后往下滑，发现提示
![hint](https://github.com/0xhakana-ptr/picx-images-hosting/raw/master/image.0b6f54.png)
所以从偏移0xD开始，逐个读取调色板中每个颜色分量字节的最低位，按顺序拼成比特流，每8bit组成一个字节，转成字符，读到全0的字节时停止，前面拼出的字符串就是flag。
exp:
```python
def extract_lsb_palette(gif_path):
    with open(gif_path, 'rb') as f:
        data = f.read()

    packed_field = data[10]
    has_gct = (packed_field & 0b10000000) >> 7
    if not has_gct:
        return "No GCT"

    gct_size_bits = packed_field & 0b00000111
    gct_bytes_len = 3 * (2 ** (gct_size_bits + 1))

    gct_start_offset = 13
    
    # 提取所有最低位
    bin_str = ''
    for i in range(gct_bytes_len):
        bin_str += str(data[gct_start_offset + i] & 1)

    # 每8位转换回ASCII字符
    flag = ''
    for i in range(0, len(bin_str), 8):
        byte_val = int(bin_str[i:i+8], 2)
        if byte_val == 0: #结束束符
            break
        flag += chr(byte_val)
            
    return flag

print(extract_lsb_palette('flag.gif'))
```
