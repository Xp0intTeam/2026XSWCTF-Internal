#!/usr/bin/env python3
"""CanopyLink 01 温室网关 Modbus/TCP 服务（纯 Python 标准库）。

只监听 0.0.0.0:1502。序列号和环境读数属于容器实例；challenge、90 秒认证窗口
属于单条 TCP 连接。重连会生成新 challenge，认证值不能在连接之间重放。

动态 flag 仅由 entrypoint 从 GZCTF_FLAG 写入 /run/ctf/flag（仅服务进程可读），
启动后即从环境变量移除；flag 只出现在维护窗口的响应中，且仅在认证有效期内。
"""
import hashlib
import hmac
import secrets
import socket
import struct
import sys
import threading
import time

from canonical import (
    AUTH_FC,
    FC_MEI_DEVICE_ID,
    FC_READ_HOLDING,
    HUMI_REG,
    KEY,
    MAX_FLAG_BYTES,
    MAX_READ_QTY,
    MODBUS_MAX_PDU,
    NONCE_REG_HI,
    NONCE_REG_LO,
    RESP_LEN,
    SERIAL_HEX_LEN,
    SERIAL_PREFIX,
    TEMP_REG,
    WINDOW_ADDR,
    WINDOW_REGS,
    WINDOW_SECONDS,
)

LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = 1502
FLAG_FILE = "/run/ctf/flag"

CONN_IDLE_TIMEOUT = 30.0   # 连接空闲超时（秒）
CONN_MAX_AGE = 300.0       # 连接总时长上限（秒）

EXC_ILLEGAL_FUNCTION = 0x01
EXC_ILLEGAL_ADDRESS = 0x02
EXC_ILLEGAL_VALUE = 0x03


class ModbusError(Exception):
    def __init__(self, code):
        super().__init__(f"modbus exception {code:#04x}")
        self.code = code


def load_flag():
    with open(FLAG_FILE, "rb") as f:
        data = f.read()
    if not data:
        raise SystemExit("flag file is empty; refusing to start")
    data = data.rstrip(b"\n")
    if len(data) > MAX_FLAG_BYTES:
        raise SystemExit(
            f"flag too long ({len(data)} bytes, max {MAX_FLAG_BYTES}); refusing to start"
        )
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise SystemExit("flag is not valid UTF-8; refusing to start")
    return data


class ConnectionState:
    """单条 TCP 连接的 challenge 与授权状态。"""

    def __init__(self):
        self.nonce = secrets.randbits(32)
        self.auth_expiry = 0.0

    def is_authed(self):
        return time.monotonic() < self.auth_expiry


class Gateway:
    """单个容器实例的不可变设备状态与维护窗口。"""

    def __init__(self, flag: bytes):
        self.flag = flag
        self.serial = SERIAL_PREFIX + secrets.token_hex(SERIAL_HEX_LEN // 2).upper()
        self.telemetry_seed = secrets.randbits(32)
        self.window = self._build_window(flag)

    @staticmethod
    def new_state():
        return ConnectionState()

    @staticmethod
    def _build_window(flag: bytes):
        # 首寄存器 = flag UTF-8 字节数，其后按高字节在前打包；补零到整窗。
        words = [len(flag)]
        for i in range(0, len(flag), 2):
            chunk = flag[i : i + 2]
            if len(chunk) == 1:
                chunk += b"\x00"
            words.append(int.from_bytes(chunk, "big"))
        words += [0] * (WINDOW_REGS - len(words))
        return words

    def temperature(self):
        return 150 + (self.telemetry_seed % 151)  # 15.0 .. 30.0 ℃

    def humidity(self):
        return 500 + ((self.telemetry_seed >> 11) % 201)  # 50.0 .. 70.0 %

    def try_auth(self, state: ConnectionState, response: bytes):
        """比较当前连接的 8 字节响应；成功后轮换 challenge 并开启 90 秒窗口。"""
        msg = self.serial.encode("ascii") + b":" + state.nonce.to_bytes(4, "big")
        expected = hmac.new(KEY, msg, hashlib.sha256).digest()[:RESP_LEN]
        if hmac.compare_digest(expected, response):
            old_nonce = state.nonce
            while state.nonce == old_nonce:
                state.nonce = secrets.randbits(32)
            state.auth_expiry = time.monotonic() + WINDOW_SECONDS
            return True
        return False

    def read_register(self, state: ConnectionState, addr):
        if addr == TEMP_REG:
            return self.temperature() & 0xFFFF
        if addr == HUMI_REG:
            return self.humidity() & 0xFFFF
        if addr == NONCE_REG_HI:
            return (state.nonce >> 16) & 0xFFFF
        if addr == NONCE_REG_LO:
            return state.nonce & 0xFFFF
        if WINDOW_ADDR <= addr < WINDOW_ADDR + WINDOW_REGS:
            if not state.is_authed():
                raise ModbusError(EXC_ILLEGAL_ADDRESS)
            return self.window[addr - WINDOW_ADDR]
        raise ModbusError(EXC_ILLEGAL_ADDRESS)

    def handle_fc03(self, state: ConnectionState, addr, qty):
        if not 1 <= qty <= MAX_READ_QTY:
            raise ModbusError(EXC_ILLEGAL_VALUE)
        values = [self.read_register(state, a) for a in range(addr, addr + qty)]
        return bytes([FC_READ_HOLDING, len(values) * 2]) + b"".join(
            struct.pack(">H", v) for v in values
        )

    def handle_mei(self, data):
        if len(data) < 2 or data[0] != 0x0E:
            raise ModbusError(EXC_ILLEGAL_VALUE)
        code = data[1]  # 0x01 基本流访问 / 0x04 单个对象访问
        obj = data[2] if len(data) > 2 else 0
        objects = [
            (0x00, b"CanopyLink Inc."),
            (0x01, b"CL01-Gateway"),
            (0x80, self.serial.encode("ascii")),
        ]
        if code == 0x01:
            chosen = objects
        elif code == 0x04:
            chosen = [(i, v) for i, v in objects if i == obj]
        else:
            raise ModbusError(EXC_ILLEGAL_VALUE)
        resp = bytes([0x0E, code, 0x01, 0x00, 0x00, len(chosen)])
        for i, v in chosen:
            resp += bytes([i, len(v)]) + v
        return resp

    def handle_auth(self, state: ConnectionState, data):
        if len(data) != RESP_LEN:
            raise ModbusError(EXC_ILLEGAL_VALUE)
        if self.try_auth(state, data):
            return b"\x00"
        raise ModbusError(EXC_ILLEGAL_VALUE)

    def dispatch(self, state: ConnectionState, pdu: bytes):
        fc = pdu[0]
        data = pdu[1:]
        if fc == FC_READ_HOLDING:
            if len(data) != 4:
                raise ModbusError(EXC_ILLEGAL_VALUE)
            addr, qty = struct.unpack(">HH", data)
            return self.handle_fc03(state, addr, qty)
        if fc == FC_MEI_DEVICE_ID:
            return bytes([fc]) + self.handle_mei(data)
        if fc == AUTH_FC:
            return bytes([fc]) + self.handle_auth(state, data)
        raise ModbusError(EXC_ILLEGAL_FUNCTION)


def recv_exact(conn, n):
    buf = b""
    while len(buf) < n:
        chunk = conn.recv(n - len(buf))
        if not chunk:
            return None
        buf += chunk
    return buf


def handle_connection(gw: Gateway, conn, peer):
    state = gw.new_state()
    conn.settimeout(CONN_IDLE_TIMEOUT)
    deadline = time.monotonic() + CONN_MAX_AGE
    try:
        while time.monotonic() < deadline:
            hdr = recv_exact(conn, 7)
            if hdr is None:
                break
            tid, pid, length, unit = struct.unpack(">HHHB", hdr)
            if pid != 0:  # 协议错误：丢弃连接
                break
            if length < 2 or length > MODBUS_MAX_PDU:  # MBAP 长度检查 + 请求尺寸上限
                break
            pdu = recv_exact(conn, length - 1)
            if pdu is None:
                break
            try:
                resp_pdu = gw.dispatch(state, pdu)
            except ModbusError as e:
                resp_pdu = bytes([pdu[0] | 0x80, e.code])
            frame = struct.pack(">HHHB", tid, 0, len(resp_pdu) + 1, unit) + resp_pdu
            conn.sendall(frame)
    except (socket.timeout, ConnectionError, OSError):
        pass  # 空闲超时或对端断开：正常收尾
    finally:
        try:
            conn.close()
        except OSError:
            pass


def main():
    flag = load_flag()
    gw = Gateway(flag)
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((LISTEN_HOST, LISTEN_PORT))
    srv.listen(32)
    print(f"CanopyLink 01 gateway listening on {LISTEN_HOST}:{LISTEN_PORT}", flush=True)
    while True:
        conn, addr = srv.accept()
        t = threading.Thread(
            target=handle_connection, args=(gw, conn, addr), daemon=True
        )
        t.start()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
