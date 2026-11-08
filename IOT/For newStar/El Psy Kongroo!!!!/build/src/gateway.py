#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gateway.py — 未来道具研究所网关 (单端口多协议分流)

研究所在秋叶原的这栋楼里只拉了一根网线 (Rounder 也数不清里面跑了几种协议):
对外只暴露一个端口, 按协议分流到内部服务:

  MQTT (CONNECT 首字节恒为 0x10)           -> 127.0.0.1:18830  (mosquitto)
  HTTP (首字节恒为 ASCII, 'GET'/'POST'...) -> 127.0.0.1:8000   (主控台)

用法: python gateway.py [listen_port]   (默认 8080)
"""
import os
import socket
import sys
import threading

MQTT_BACKEND = ("127.0.0.1", int(os.environ.get("MQTT_PORT", "18830")))
HTTP_BACKEND = ("127.0.0.1", int(os.environ.get("HTTP_PORT", "8000")))
IDLE_TIMEOUT = 600


def pipe(src, dst):
    try:
        src.settimeout(IDLE_TIMEOUT)
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def handle(client):
    try:
        client.settimeout(15)
        first = client.recv(1, socket.MSG_PEEK)   # 偷看首字节, 不消费
        if not first:
            client.close()
            return
        # MQTT 客户端连接后第一个包必定是 CONNECT (type 0x10)
        backend = MQTT_BACKEND if first == b"\x10" else HTTP_BACKEND
        upstream = socket.create_connection(backend, timeout=10)
    except OSError:
        try:
            client.close()
        except OSError:
            pass
        return

    client.settimeout(None)
    tag = "MQTT" if backend == MQTT_BACKEND else "HTTP"
    print("[gateway] %s -> %s:%d (%s)"
          % (client.getpeername()[0], backend[0], backend[1], tag))

    t = threading.Thread(target=pipe, args=(client, upstream), daemon=True)
    t.start()
    pipe(upstream, client)
    t.join(timeout=IDLE_TIMEOUT)
    for s in (client, upstream):
        try:
            s.close()
        except OSError:
            pass


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("GATEWAY_PORT", "8080"))
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", port))
    srv.listen(64)
    print("[gateway] 研究所网关上线 :%d  (MQTT->%s, HTTP->%s)"
          % (port, MQTT_BACKEND, HTTP_BACKEND))
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
