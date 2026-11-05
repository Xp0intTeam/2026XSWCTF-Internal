#!/usr/bin/env python3
"""容器健康检查：对本机 1502 端口做一次真实的 0x03 读 0x0000。

只读前台温度寄存器，不触碰 flag 相关数据；不开放任何额外端口。
"""
import socket
import struct
import sys


def main():
    try:
        s = socket.create_connection(("127.0.0.1", 1502), timeout=3)
    except OSError:
        return 1
    s.settimeout(3)
    try:
        frame = struct.pack(">HHHBB", 0x0001, 0, 6, 1, 0x03) + struct.pack(">HH", 0x0000, 1)
        s.sendall(frame)
        hdr = b""
        while len(hdr) < 7:
            chunk = s.recv(7 - len(hdr))
            if not chunk:
                return 1
            hdr += chunk
        tid, pid, length, unit = struct.unpack(">HHHB", hdr)
        body = b""
        while len(body) < length - 1:
            chunk = s.recv(length - 1 - len(body))
            if not chunk:
                return 1
            body += chunk
        return 0 if (tid == 0x0001 and pid == 0 and body[0] == 0x03 and len(body) == 4) else 1
    except OSError:
        return 1
    finally:
        s.close()


if __name__ == "__main__":
    sys.exit(main())
