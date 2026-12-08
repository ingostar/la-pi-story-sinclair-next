"""Pack room images into 8 KiB pages for a compact, standalone NEX."""
from collections import defaultdict, deque
from pathlib import Path

PAGE_SIZE = 8192
FIRST_PAGE = 32


def compress(data):
    """LZ literals and short-distance matches, with two-byte back references."""
    seen = defaultdict(lambda: deque(maxlen=16))
    output = bytearray()
    literal = bytearray()
    offset = 0

    def flush():
        if literal:
            output.append(len(literal))
            output.extend(literal)
            literal.clear()

    while offset < len(data):
        length, distance = 0, 0
        key = data[offset:offset+3]
        limit = min(130, len(data) - offset)
        for source in reversed(seen[key]):
            count = 3
            while count < limit and data[source+count] == data[offset+count]:
                count += 1
            if count > length:
                length, distance = count, offset-source
                if count == limit:
                    break
        if length >= 4:
            flush()
            output.extend((128 | (length-3), distance & 255, distance >> 8))
        else:
            length = 1
            literal.append(data[offset])
            if len(literal) == 127:
                flush()
        for i in range(offset, min(offset+length, len(data)-2)):
            seen[data[i:i+3]].append(i)
        offset += length

    flush()
    output.append(0)
    return bytes(output)


def unpack(encoded):
    """Reference decoder used by the asset build to check each packed strip."""
    result = bytearray()
    i = 0
    while token := encoded[i]:
        i += 1
        if token < 128:
            result.extend(encoded[i:i+token])
            i += token
        else:
            distance = encoded[i] + encoded[i+1] * 256
            i += 2
            for _ in range((token & 127)+3):
                result.append(result[-distance])
    return result


def pack_screens(build: Path, screens, output):
    strips = []
    for name in screens:
        if name is None:
            strips.extend((b"",)*3)
            continue
        image = (build / name).read_bytes()
        assert len(image) == 49152
        for i in range(0, len(image), 16384):
            strip = image[i:i+16384]
            compressed = compress(strip)
            assert unpack(compressed) == strip and len(compressed) <= PAGE_SIZE, name
            strips.append(compressed)
    placements = {}
    pages = []
    for index in sorted(range(len(strips)), key=lambda i: -len(strips[i])):
        strip = strips[index]
        if not strip:
            placements[index] = (0, 0)
            continue
        for page, contents in enumerate(pages):
            if len(contents) + len(strip) <= PAGE_SIZE:
                break
        else:
            page = len(pages)
            contents = bytearray()
            pages.append(contents)
        placements[index] = (FIRST_PAGE+page, 0xc000+len(contents))
        contents.extend(strip)

    with (build / "screens.inc").open("w") as table:
        table.write("screen_strips:\n")
        for i in range(len(strips)):
            page, address = placements[i]
            table.write(f"    db {page}\n    dw ${address:04x}\n")
    assert FIRST_PAGE+len(pages) <= 224
    print(f"Packed {len(screens)} screens into {len(pages)} RAM pages")
    (build / "packed.bin").write_bytes(b"".join(page.ljust(PAGE_SIZE, b"\0") for page in pages))
    for i in range(len(pages)):
        output.write(f'    MMU 6, {FIRST_PAGE+i}, $c000\n')
        output.write(f'    INCBIN "build/packed.bin", {i*PAGE_SIZE}, {PAGE_SIZE}\n')
    return FIRST_PAGE + len(pages)
