#!/usr/bin/env python3
"""
OfficeMatrix 631 — 正常打印入门客户端（选手包附赠）。

只做一件事：向队列提交一份普通打印作业，然后轮询预览页把渲染结果取回来。
没有解题 payload，也没有任何"技巧"。

用法：
  Windows : py -3 ipp_starter.py HOST PORT
  Linux   : python3 ipp_starter.py HOST PORT

如果想研究"作业属性"，找下面 PAGE_BORDER 那一行：它把一个 textWithoutLanguage
类型的作业属性随作业一起提交给设备。其余代码都可以不动。
"""
import random
import socket
import string
import struct
import sys
import time

QUEUE = "OfficeMatrix"
PAGE_BORDER = "none"        # <- 正常的作业属性值；要研究作业属性就从这里改起
DOC = (b"%!PS-Adobe-3.0\n"
       b"%%Pages: 1\n"
       b"/Courier findfont 18 scalefont setfont\n"
       b"72 720 moveto (Hello from the OfficeMatrix starter!) show\n"
       b"showpage\n"
       b"%%EOF\n")

# IPP 值标签（RFC 8010）
TAG_CHARSET = 0x47
TAG_LANGUAGE = 0x48
TAG_URI = 0x45
TAG_NAME = 0x42       # nameWithoutLanguage
TAG_MIMETYPE = 0x49
TAG_TEXT = 0x41       # textWithoutLanguage


def attr(tag, name, value):
    """一个 IPP 属性：value-tag(1) | name-len(2) | name | value-len(2) | value（大端）。"""
    if isinstance(value, str):
        value = value.encode("utf-8")
    nb = name.encode("ascii")
    return bytes([tag]) + struct.pack(">H", len(nb)) + nb + struct.pack(">H", len(value)) + value


def make_job_name():
    """生成一个合法的取件码：8~64 位，字母/数字/_/-。"""
    alphabet = string.ascii_lowercase + string.digits
    return "omx" + "".join(random.choice(alphabet) for _ in range(20))


def ipp_print_job(host, port, job_name):
    # IPP 报文：version(2) | operation(2) | request-id(4)，随后是属性组
    ipp = struct.pack(">HHI", 0x0200, 0x0002, 1)          # IPP 2.0, Print-Job
    ipp += bytes([0x01])                                   # operation attributes 组
    ipp += attr(TAG_CHARSET, "attributes-charset", "utf-8")
    ipp += attr(TAG_LANGUAGE, "attributes-natural-language", "en-us")
    ipp += attr(TAG_URI, "printer-uri", "ipp://%s:%d/printers/%s" % (host, port, QUEUE))
    ipp += bytes([0x02])                                   # job attributes 组
    ipp += attr(TAG_NAME, "job-name", job_name)
    ipp += attr(TAG_MIMETYPE, "document-format", "application/postscript")
    ipp += attr(TAG_TEXT, "page-border", PAGE_BORDER)
    ipp += bytes([0x03]) + DOC                             # 属性结束 0x03 + 文档数据

    # IPP 走 HTTP POST。这里故意用 HTTP/1.0 + 读到 EOF：
    # 平台反代对 1.0 请求不会用分块（chunked）编码应答，读到连接关闭即得到完整响应。
    http = ("POST /printers/%s HTTP/1.0\r\n"
            "Host: %s:%d\r\n"
            "Content-Type: application/ipp\r\n"
            "Content-Length: %d\r\n\r\n" % (QUEUE, host, port, len(ipp))).encode("ascii")

    s = socket.create_connection((host, port), timeout=15)
    try:
        s.sendall(http + ipp)
        resp = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            resp += chunk
    finally:
        s.close()

    head, body = resp.split(b"\r\n\r\n", 1)
    http_line = head.split(b"\r\n", 1)[0].decode("latin-1", "replace")
    status = struct.unpack(">H", body[2:4])[0]             # IPP status-code
    return http_line, status


def fetch_text(host, port, path, timeout=10):
    """极简 HTTP GET（HTTP/1.0 + 读到 EOF），不经过系统代理。"""
    req = ("GET %s HTTP/1.0\r\nHost: %s:%d\r\n\r\n" % (path, host, port)).encode("ascii")
    s = socket.create_connection((host, port), timeout=timeout)
    try:
        s.sendall(req)
        data = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            data += chunk
    finally:
        s.close()
    head, body = data.split(b"\r\n\r\n", 1)
    first = head.split(b"\r\n", 1)[0].decode("latin-1", "replace")
    parts = first.split()
    code = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
    return code, body.decode("utf-8", "replace")


def main():
    if len(sys.argv) != 3:
        print("用法: py -3 ipp_starter.py HOST PORT   （Linux: python3 ipp_starter.py HOST PORT）")
        return 2
    host, port = sys.argv[1], int(sys.argv[2])
    job_name = make_job_name()

    print("[1/3] 提交打印作业（作业名/取件码 = %s）" % job_name)
    http_line, status = ipp_print_job(host, port, job_name)
    print("      HTTP: %s" % http_line)
    print("      IPP status-code: 0x%04x（0x0000 = successful-ok，只代表作业被接受）" % status)

    print("[2/3] 等渲染完成，轮询预览页 ...")
    code, body = 0, ""
    for _ in range(30):
        code, body = fetch_text(host, port, "/preview/%s" % job_name)
        if code == 200 and body:
            break
        time.sleep(1)

    if code != 200 or not body:
        print("      （30 秒内没等到预览结果。先确认打印请求是否被接受；")
        print("       如果设备被之前的尝试弄坏了，可以用恢复入口：")
        print("       curl -X POST http://%s:%d/reset" % (host, port))
        return 1

    print("[3/3] 取回成功，渲染内容如下：")
    for line in body.splitlines():
        print("      | %s" % line)

    print()
    print("取件码 : %s" % job_name)
    print("预览页 : http://%s:%d/preview/%s" % (host, port, job_name))
    print("PPD    : http://%s:%d/printers/OfficeMatrix.ppd" % (host, port))
    print("提示   : ipp_starter.py 里的 PAGE_BORDER 一行是作业属性，可以从那里开始改。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
