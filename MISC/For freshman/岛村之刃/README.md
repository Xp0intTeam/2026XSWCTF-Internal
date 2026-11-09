- **题目名称：** 岛村之刃
- **题目类型：** MISC
- **题目难度：** 新生专属
- **出题人：**comyugetsu
- **考点：**半角逗号和全角逗号，二进制转ASCII
- **描述：**好多逗号，好麻烦啊~~~
- **flag：**静态
- **Writeup：**
根据提示仔细观察逗号，发现有全角和半角之分
全角 ， = 0，半角 , = 1
当然选手并不知道哪个要转1哪个要转0，那就两种映射都试试
之后二进制转ASCII
所以exp会尝试两种映射，哪个输出flag哪个就对

```python
with open('flag.txt', 'r', encoding='utf-8') as f:
    text = f.read()

binary_str = ""
binary_str_ex = ""
for char in text:
    if char == ',':
        binary_str += '1'
        binary_str_ex += '0'
    elif char == '，':
        binary_str += '0'
        binary_str_ex += '1'

# 按8位切割并转ASCII
flag = ""
for i in range(0, len(binary_str), 8):
    byte = binary_str[i:i+8]
    if len(byte) == 8:
        flag += chr(int(byte, 2))

flag_ex = ""
for i in range(0, len(binary_str_ex), 8):
    byte_ex = binary_str_ex[i:i+8]
    if len(byte_ex) == 8:
        flag_ex += chr(int(byte_ex, 2))

print(flag,flag_ex)
```