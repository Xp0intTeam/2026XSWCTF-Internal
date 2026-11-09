"""CanopyLink 01 协议与认证的唯一规范源 (single source of truth).

本文件同时被以下两处消费，保证"固件说一套、服务跑另一套"不可能发生：

- build/src/server.py                容器内真实运行的服务；
- build/tools/generate_ota.py        生成 player/CanopyLink01-update.tar.gz；
                                     ELF 固定自检向量与本文件的 HMAC 结果核对。

修改任何协议参数都必须改这里，然后重新生成 OTA 包。
"""

# ---- 设备共用 HMAC 密钥（固件中泄露的"共享秘密"） ----
# 16 字节常量，所有出厂单元相同；选手需从 OTA 的 ELF 和校准数据恢复。
KEY = b"CL01-shared-key!"

# ---- 认证参数 ----
HMAC_ALGO = "HMAC-SHA256"
RESP_LEN = 8                       # 认证响应取摘要前 8 字节
# 认证消息 = 序列号 ASCII 字节 + b":" + 随机数 4 字节大端表示
MSG_FORMAT = "serial_ascii + b':' + nonce_be32"
WINDOW_SECONDS = 90                # 单连接认证成功后的维护窗口有效期

# ---- 设备身份 ----
SERIAL_PREFIX = "CL01-"            # 序列号前缀
SERIAL_HEX_LEN = 8                 # 序列号十六进制字符数（如 CL01-3FA20C17）

# ---- 寄存器布局 ----
TEMP_REG = 0x0000                  # 温度，摄氏度 ×10
HUMI_REG = 0x0001                  # 湿度，百分比 ×10
NONCE_REG_HI = 0x0100              # 当前连接 challenge 高字
NONCE_REG_LO = 0x0101              # 当前连接 challenge 低字（高字在前组成 32 位）
WINDOW_ADDR = 0xF000               # 维护窗口起始寄存器
WINDOW_REGS = 125                  # 维护窗口寄存器总数（首寄存器是载荷字节数）

# ---- 功能码 ----
FC_READ_HOLDING = 0x03             # 标准读保持寄存器
FC_MEI_DEVICE_ID = 0x2B            # 读设备身份 (MEI 类型 0x0E, 厂商对象 0x80=序列号)
AUTH_FC = 0x41                     # 厂商维护认证功能码

# ---- 边界 ----
MAX_FLAG_BYTES = 240               # flag UTF-8 字节数上限（保证窗口不溢出/不截断）
MODBUS_MAX_PDU = 253               # MBAP 长度字段上限（含单元号），即请求尺寸上限
MAX_READ_QTY = 125                 # 单次 0x03 读取寄存器数量上限
