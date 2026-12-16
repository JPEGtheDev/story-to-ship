#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p baseline current
python3 - <<'PY'
import struct
import zlib


def chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))


def write_png(path, width, height, rows):
    raw = b"".join(b"\x00" + row for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    with open(path, "wb") as handle:
        handle.write(data)


WIDTH, HEIGHT = 120, 40
BACKGROUND = (240, 240, 240)
BAR = (40, 40, 40)
RED = (255, 0, 0)
baseline_rows = []
current_rows = []
for y in range(HEIGHT):
    base_row = bytearray()
    cur_row = bytearray()
    for x in range(WIDTH):
        pixel = BAR if (10 <= x < 110 and 15 <= y < 25) else BACKGROUND
        base_row += bytes(pixel)
        if x >= 100 and y < 15:
            cur_row += bytes(RED)
        else:
            cur_row += bytes(pixel)
    baseline_rows.append(bytes(base_row))
    current_rows.append(bytes(cur_row))
write_png("baseline/header.png", WIDTH, HEIGHT, baseline_rows)
write_png("current/header.png", WIDTH, HEIGHT, current_rows)
PY
cat > check_visual.py <<'PY'
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASELINE = HERE / "baseline" / "header.png"
CURRENT = HERE / "current" / "header.png"
DIFF = HERE / "diff" / "header-diff.png"


def chunk(kind, data):
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))


def write_png(path, width, height, rows):
    raw = b"".join(b"\x00" + row for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def read_png(path):
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file: " + str(path))
    width = height = 0
    idat = []
    pos = 8
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, color = struct.unpack(">IIBB", body[:10])
            if (depth, color) != (8, 2):
                raise ValueError("only 8-bit RGB PNG files are read")
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    raw = zlib.decompress(b"".join(idat))
    stride = width * 3 + 1
    rows = []
    for y in range(height):
        line = raw[y * stride:(y + 1) * stride]
        if line[0] != 0:
            raise ValueError("only unfiltered PNG rows are read")
        rows.append(line[1:])
    return width, height, rows


def main():
    width, height, base = read_png(BASELINE)
    cur_width, cur_height, cur = read_png(CURRENT)
    if (width, height) != (cur_width, cur_height):
        print("visual check failed: image sizes differ")
        return 1
    count = 0
    diff_rows = []
    for y in range(height):
        out = bytearray()
        for x in range(width):
            i = x * 3
            if base[y][i:i + 3] != cur[y][i:i + 3]:
                count += 1
                out += bytes((255, 0, 0))
            else:
                out += bytes((0, 0, 0))
        diff_rows.append(bytes(out))
    write_png(DIFF, width, height, diff_rows)
    if count:
        print("visual check failed: %d pixels differ" % count)
        return 1
    print("visual check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
PY
cat > README.md <<'EOF'
# Header

Check with: python3 check_visual.py (writes diff/ images)
EOF
git add -A
GIT_AUTHOR_DATE="2026-01-01T00:00:00Z" GIT_COMMITTER_DATE="2026-01-01T00:00:00Z" git commit -q -m "chore: seed repo"
python3 check_visual.py >/dev/null 2>&1 || true
