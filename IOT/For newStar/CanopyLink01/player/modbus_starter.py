#!/usr/bin/env python3
"""CanopyLink 01 温室网关 · Modbus/TCP 入门客户端（纯 Python 标准库，无需 pip）。

用法:
    py -3 modbus_starter.py HOST PORT        (Windows)
    python3 modbus_starter.py HOST PORT      (Linux / macOS)

它做的事情:
    1. 连接网关，读取前台温湿度;
    2. 通过设备身份功能码读回设备序列号;
    3. 读回维护随机数;
    4. 把下面的 request_pdu() / read_registers() 留给你复用，
       其余线索在 OTA 更新包里。

需要发自定义功能码或读一段寄存器时，可复用 request_pdu() 与
read_registers()，不必重写收发包逻辑。
"""
import secrets
import socket
import struct
import sys


class ModbusError(Exception):
    """服务端返回 Modbus 异常响应时抛出，code 为异常码。"""

    def __init__(self, function_code, code):
        super().__init__(f"Modbus exception: function {function_code:#04x} -> code {code:#04x}")
        self.function_code = function_code
        self.code = code


class ProtocolError(Exception):
    """MBAP 头不一致、连接中断等协议层错误。"""


def connect(host, port, timeout=10.0):
    """建立到网关的 TCP 连接。"""
    s = socket.create_connection((host, port), timeout=timeout)
    s.settimeout(timeout)
    return s


def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ProtocolError("connection closed by peer")
        buf += chunk
    return buf


def request_pdu(sock, unit_id, function_code, data=b""):
    """发送一个 Modbus/TCP 请求，返回 (响应功能码, 响应数据字节串)。

    Modbus/TCP 帧 = MBAP 头(事务ID/协议ID/长度/单元号) + PDU(功能码+数据)。
    本函数自动处理 MBAP 打包、事务 ID 回显校验与异常响应识别。

    示例: request_pdu(s, 1, 0x03, struct.pack(">HH", 0x0000, 2))
    """
    tid = secrets.randbelow(0x10000)
    pdu = bytes([function_code]) + data
    frame = struct.pack(">HHHB", tid, 0, len(pdu) + 1, unit_id) + pdu
    sock.sendall(frame)

    hdr = _recv_exact(sock, 7)
    rtid, rpid, rlen, runit = struct.unpack(">HHHB", hdr)
    if rpid != 0:
        raise ProtocolError("bad protocol id in MBAP header")
    if rtid != tid:
        raise ProtocolError(f"transaction id mismatch: sent {tid:#06x}, got {rtid:#06x}")
    resp = _recv_exact(sock, rlen - 1)

    rfc = resp[0]
    if rfc & 0x80:  # 异常响应: 功能码最高位置 1，后跟 1 字节异常码
        raise ModbusError(rfc & 0x7F, resp[1])
    if rfc != function_code:
        raise ProtocolError(f"unexpected function code in response: {rfc:#04x}")
    return rfc, resp[1:]


def read_registers(sock, unit_id, address, count):
    """标准功能码 0x03: 读 `count` 个保持寄存器，返回整数列表（高字节在前）。"""
    fc, data = request_pdu(sock, unit_id, 0x03, struct.pack(">HH", address, count))
    if data[0] != count * 2:
        raise ProtocolError("register payload length mismatch")
    return list(struct.unpack(f">{count}H", data[1 : 1 + count * 2]))


def read_device_serial(sock, unit_id):
    """功能码 0x2B / MEI 0x0E: 读设备身份对象列表，取出厂商对象 0x80（序列号）。"""
    fc, data = request_pdu(sock, unit_id, 0x2B, bytes([0x0E, 0x01, 0x00]))
    # 响应: [MEI=0x0E, 访问码, 一致性等级, 后续标志, 下一对象ID, 对象数,
    #        对象0: ID, 长度, 值..., ...]
    if len(data) < 6 or data[0] != 0x0E:
        raise ProtocolError("malformed device-id response")
    objects = {}
    pos = 6
    for _ in range(data[5]):
        obj_id, obj_len = data[pos], data[pos + 1]
        objects[obj_id] = data[pos + 2 : pos + 2 + obj_len].decode("ascii")
        pos += 2 + obj_len
    if 0x80 not in objects:
        raise ProtocolError("vendor object 0x80 (serial) not found in response")
    return objects[0x80]


def main():
    if len(sys.argv) < 3:
        print("usage: modbus_starter.py HOST PORT", file=sys.stderr)
        return 2
    host, port = sys.argv[1], int(sys.argv[2])

    s = connect(host, port)
    try:
        print(f"CanopyLink 01 温室网关 · 已连接 {host}:{port}\n")

        # 1. 前台读数：0x0000 温度、0x0001 湿度（值 = 实际值 ×10）
        regs = read_registers(s, 1, 0x0000, 2)
        print("--- 前台读数 (功能码 0x03) ---")
        print(f"温度: {regs[0] / 10:.1f} ℃   (寄存器 0x0000, 原始值 {regs[0]})")
        print(f"湿度: {regs[1] / 10:.1f} %   (寄存器 0x0001, 原始值 {regs[1]})")

        # 2. 设备身份：0x2B/0x0E 的厂商对象 0x80
        serial = read_device_serial(s, 1)
        print("\n--- 设备身份 (功能码 0x2B / MEI 0x0E, 厂商对象 0x80) ---")
        print(f"序列号: {serial}")

        # 3. 维护随机数：0x0100(高字) 0x0101(低字) 组成 32 位无符号数
        nonce_regs = read_registers(s, 1, 0x0100, 2)
        nonce = (nonce_regs[0] << 16) | nonce_regs[1]
        print("\n--- 维护随机数 (寄存器 0x0100/0x0101, 高字在前) ---")
        print(f"nonce = 0x{nonce:08X}  ({nonce})")

        print(
            "\n--- 下一步 ---\n"
            "继续查看 OTA 包中的寄存器摘录、工厂验收记录和诊断组件。\n"
            "本文件开头的 request_pdu(s, unit, function_code, data) 与\n"
            "read_registers(s, unit, address, count) 可直接复用。\n"
            "原始 Modbus/TCP 帧的拆分方式可参考 request_pdu()。"
        )
        return 0
    except ModbusError as e:
        print(f"[!] {e}", file=sys.stderr)
        return 1
    finally:
        s.close()


if __name__ == "__main__":
    sys.exit(main())
