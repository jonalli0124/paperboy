#!/usr/bin/env python3
"""Check a downloaded e-ink frame before it is published.

    check_frame.py frame PNG INDEX   exit 0 if both pass and INDEX's sha256 is PNG's (what pull_frame.sh runs)
    check_frame.py png FILE          exit 0 if FILE is a frame picture
    check_frame.py index FILE        exit 0 if FILE is a small JSON object with the gallery's fields

Exit 1 with one line on stderr if a check fails; a failed check means nothing is published. Exit 2 on bad usage.

A frame picture is exactly what the gallery's make_frame.py writes, and nothing else:

- 3 MB at most, read before anything is parsed;
- the PNG signature, then the chunks IHDR, PLTE, one or more IDAT in a row, IEND, and no byte after IEND. Every
  other chunk is refused (tRNS, text, animation, anything), and every chunk's checksum must be right;
- 1200 x 1600, a palette (indexed-colour) image of bit depth 1, 2, 4 or 8, not interlaced;
- a palette of at most six entries, each one of the six pure inks;
- image data that inflates to exactly the expected length (inflating stops one byte past it, so a zlib bomb
  costs at most that much memory), with filter type 0 on every row (make_frame.py writes only that), and every
  pixel's index inside the palette.

These checks use only the standard library. If Pillow is installed it also decodes the picture and counts the
colours, as a second opinion; it only runs on a file that has already passed.
"""
import hashlib
import json
import re
import struct
import sys
import zlib

WIDTH, HEIGHT = 1200, 1600
MAX_PNG = 3 * 1024 * 1024
MAX_INDEX = 64 * 1024
INKS = {(0, 0, 0), (255, 255, 255), (255, 255, 0), (255, 0, 0), (0, 0, 255), (0, 255, 0)}
SIGNATURE = b"\x89PNG\r\n\x1a\n"
ALLOWED = {b"IHDR", b"PLTE", b"IDAT", b"IEND"}
SHA256 = re.compile(r"^[0-9a-f]{64}$")
INDEX_FIELDS = {"slot": int, "utc": str, "format": str, "headline": str, "model": str, "sha256": str}


class Bad(Exception):
    pass


def _read(path, limit):
    with open(path, "rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise Bad(f"over {limit} bytes")
    if not data:
        raise Bad("empty file")
    return data


def _chunks(data):
    """Every chunk in order, with its checksum checked; refuses anything after IEND or a missing IEND."""
    if not data.startswith(SIGNATURE):
        raise Bad("not a PNG (bad signature)")
    pos, out = len(SIGNATURE), []
    while True:
        if pos + 8 > len(data):
            raise Bad("truncated chunk header or no IEND")
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        end = pos + 12 + length
        if end > len(data):
            raise Bad("truncated chunk")
        body = data[pos + 8:pos + 8 + length]
        if zlib.crc32(kind + body) != struct.unpack(">I", data[end - 4:end])[0]:
            raise Bad("bad chunk checksum")
        if kind not in ALLOWED:
            raise Bad(f"chunk {kind.decode('latin-1')!r} is not allowed")
        out.append((kind, body))
        pos = end
        if kind == b"IEND":
            if pos != len(data):
                raise Bad("bytes after IEND")
            return out


def _valid_bytes(depth, entries):
    """The byte values whose every depth-bit field is a palette index under `entries`."""
    per = 8 // depth
    mask = (1 << depth) - 1
    return bytes(b for b in range(256) if all((b >> (depth * i)) & mask < entries for i in range(per)))


def check_png_stdlib(data):
    chunks = _chunks(data)
    names = [k for k, _ in chunks]
    if names[0] != b"IHDR" or names[1:2] != [b"PLTE"] or names[-1] != b"IEND" or len(names) < 4 \
            or any(k != b"IDAT" for k in names[2:-1]):
        raise Bad("chunks must be IHDR, PLTE, IDAT..., IEND in that order")
    ihdr = chunks[0][1]
    if len(ihdr) != 13:
        raise Bad("bad IHDR")
    width, height, depth, colour_type, compression, filtering, interlace = struct.unpack(">IIBBBBB", ihdr)
    if (width, height) != (WIDTH, HEIGHT):
        raise Bad(f"size {width}x{height}, want {WIDTH}x{HEIGHT}")
    if colour_type != 3:
        raise Bad("not a palette PNG")
    if depth not in (1, 2, 4, 8) or compression or filtering or interlace:
        raise Bad("bad bit depth, compression, filter method or interlace")
    palette = chunks[1][1]
    if not palette or len(palette) % 3 or len(palette) > 3 * len(INKS):
        raise Bad("bad palette length")
    colours = [tuple(palette[i:i + 3]) for i in range(0, len(palette), 3)]
    if not set(colours) <= INKS:
        raise Bad(f"{len(set(colours) - INKS)} palette colour(s) are not inks")

    row = 1 + (WIDTH * depth + 7) // 8
    expected = row * HEIGHT
    inflate = zlib.decompressobj()
    try:
        raw = inflate.decompress(b"".join(body for kind, body in chunks if kind == b"IDAT"), expected + 1)
    except zlib.error as exc:
        raise Bad("image data is not valid zlib") from exc
    if len(raw) != expected or not inflate.eof or inflate.unused_data or inflate.unconsumed_tail:
        raise Bad("image data is not the expected length")
    if raw[::row] != bytes(HEIGHT):
        raise Bad("a row has a filter type other than 0")
    # With every filter byte 0 (itself index 0, always in range), the rest of the bytes are raw indices.
    if raw.translate(None, _valid_bytes(depth, len(colours))):
        raise Bad("a pixel's index is outside the palette")


def check_png_pillow(path, Image):
    Image.MAX_IMAGE_PIXELS = WIDTH * HEIGHT
    try:
        with Image.open(path) as img:
            if img.format != "PNG" or img.size != (WIDTH, HEIGHT):
                raise Bad("Pillow reads a different format or size")
            img.load()
            colours = img.convert("RGB").getcolors(maxcolors=len(INKS))
    except Bad:
        raise
    except Exception as exc:  # Pillow's errors for a broken file
        raise Bad(f"Pillow can't read it ({type(exc).__name__})") from exc
    if colours is None or not {c for _, c in colours} <= INKS:
        raise Bad("Pillow finds a colour that is not an ink")


def check_png(path, use_pillow=True):
    data = _read(path, MAX_PNG)
    check_png_stdlib(data)
    if use_pillow:
        try:
            from PIL import Image
        except ImportError:
            return data
        check_png_pillow(path, Image)
    return data


def check_index(path):
    data = _read(path, MAX_INDEX)
    try:
        index = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise Bad("not JSON") from exc
    if not isinstance(index, dict):
        raise Bad("not a JSON object")
    for key, kind in INDEX_FIELDS.items():
        if not isinstance(index.get(key), kind) or isinstance(index.get(key), bool):
            raise Bad(f"missing or bad field {key!r}")
    if not 0 <= index["slot"] <= 11:
        raise Bad("slot out of range")
    if not SHA256.match(index["sha256"]):
        raise Bad("sha256 is not 64 lower-case hex digits")
    return index


def check_frame(png_path, index_path, use_pillow=True):
    data = check_png(png_path, use_pillow)
    index = check_index(index_path)
    if hashlib.sha256(data).hexdigest() != index["sha256"]:
        raise Bad("index.json is for a different picture (sha256 differs)")


def main(argv):
    usage = {"frame": 2, "png": 1, "index": 1}
    if len(argv) < 2 or argv[1] not in usage or len(argv) != 2 + usage[argv[1]]:
        print("usage: check_frame.py frame PNG INDEX | png FILE | index FILE", file=sys.stderr)
        return 2
    run = {"frame": check_frame, "png": check_png, "index": check_index}[argv[1]]
    try:
        run(*argv[2:])
    except (Bad, OSError) as exc:
        print(f"{argv[1]} check failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
