import struct


def patch_utf8_constant(data, old, new):
    """替换常量池里值为 old 的 UTF-8 常量。"""
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise SystemExit("not a class file")

    cp_count = struct.unpack(">H", data[8:10])[0]
    pos = 10
    pieces = [data[:10]]
    i = 1
    replaced = False

    while i < cp_count:
        tag = data[pos]
        if tag == 1:
            length = struct.unpack(">H", data[pos + 1:pos + 3])[0]
            value = data[pos + 3:pos + 3 + length]
            if value == old:
                encoded = new if isinstance(new, bytes) else new.encode("utf-8")
                pieces.append(bytes([1]) + struct.pack(">H", len(encoded)) + encoded)
                replaced = True
            else:
                pieces.append(data[pos:pos + 3 + length])
            pos += 3 + length
            i += 1
        elif tag in (7, 8, 16, 19, 20):
            pieces.append(data[pos:pos + 3])
            pos += 3
            i += 1
        elif tag == 15:
            pieces.append(data[pos:pos + 4])
            pos += 4
            i += 1
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            pieces.append(data[pos:pos + 5])
            pos += 5
            i += 1
        elif tag in (5, 6):
            pieces.append(data[pos:pos + 9])
            pos += 9
            i += 2
        else:
            raise SystemExit(f"unsupported constant pool tag {tag}")

    pieces.append(data[pos:])
    if not replaced:
        raise SystemExit("class name constant not found")
    return b"".join(pieces)
