#!/usr/bin/env python3
"""Pull Paperboy's panel image from Home Assistant (LAN) and publish it on the public site as eink/current.png.

Why this exists: the owner wants the e-ink edition on the public site (2026-11-28). HA writes it to
/config/www/eink/current.png (served at http://<ha-host>/local/eink/current.png); this runs on the workbench
from eink-pull.timer every 5 minutes (offset 2 min after the index write) and at boot, as runner.

Checks before anything is published: at most 3 MB, a PNG of exactly 1200 x 1600 whose every pixel is one of the six
pure inks. The picture is then re-encoded as a 6-colour palette PNG (no metadata) and checked again with
check_frame.py (from jonalli0124/home#83) before an atomic swap into ~/ticker/eink/current.png and an rsync to VM 102.
Exit 0 = published or unchanged; 1 = a check or a transfer failed (the last good copy stays).
"""
import hashlib, io, os, subprocess, sys, tempfile, urllib.request
from email.utils import formatdate
from PIL import Image

SRC = "http://<ha-host>/local/eink/current.png"
HERE = os.path.dirname(os.path.abspath(__file__))
DEST_DIR = os.path.expanduser("~/ticker/eink")
DEST = os.path.join(DEST_DIR, "current.png")
STATE = os.path.expanduser("~/.local/state/eink-pull.sha256")
PUSH = ["rsync", "-t", "--chmod=F644", "-e", "ssh -i %s -o BatchMode=yes -o ConnectTimeout=5" % os.path.expanduser("~/.ssh/public_deploy")]
INKS = [(0, 0, 0), (255, 255, 255), (255, 255, 0), (255, 0, 0), (0, 0, 255), (0, 255, 0)]
MAX = 3 * 1024 * 1024


def fail(msg):
    print("eink-pull: " + msg, file=sys.stderr)
    sys.exit(1)


def main():
    req = urllib.request.Request(SRC, headers={"User-Agent": "workbench-eink-pull/1.0"})
    if os.path.exists(DEST):
        req.add_header("If-Modified-Since", formatdate(os.path.getmtime(DEST) - 1, usegmt=True))
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read(MAX + 1)
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return push_if_needed()  # unchanged: not logged, so pull.log stays small
        fail("fetch: HTTP %s" % e.code)
    except OSError as e:
        fail("fetch: %s" % e)
    if len(data) > MAX:
        fail("larger than 3 MB")
    try:
        im = Image.open(io.BytesIO(data))
        if im.format != "PNG" or im.size != (1200, 1600):
            fail("not a 1200x1600 PNG (%s %s)" % (im.format, im.size))
        rgb = im.convert("RGB")
    except Exception as e:  # noqa: BLE001 - any decode problem means "do not publish"
        fail("decode: %s" % type(e).__name__)
    colours = rgb.getcolors(7)
    if colours is None or any(c not in INKS for _, c in colours):
        fail("pixels outside the six inks")
    pal = Image.new("P", (1, 1))
    pal.putpalette([v for c in INKS for v in c])
    out = rgb.quantize(palette=pal, dither=Image.Dither.NONE)
    png = encode_png(out)
    os.makedirs(DEST_DIR, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".current.", suffix=".png", dir=DEST_DIR)
    with os.fdopen(fd, "wb") as f:
        f.write(png)
    chk = subprocess.run([sys.executable, os.path.join(HERE, "check_frame.py"), "png", tmp], capture_output=True, text=True)
    if chk.returncode != 0:
        os.unlink(tmp); fail("check_frame: " + (chk.stderr.strip() or "failed"))
    os.chmod(tmp, 0o644)
    os.replace(tmp, DEST)
    print("eink-pull: published %d bytes, sha256 %s" % (len(png), hashlib.sha256(png).hexdigest()[:12]))
    return push_if_needed()


def encode_png(img):
    """A plain palette PNG the way check_frame.py expects: 8-bit indices, filter type 0 on every row,
    only IHDR, PLTE, IDAT and IEND, no metadata."""
    import struct
    import zlib
    w, h = img.size
    px = img.tobytes()
    raw = b"".join(b"\x00" + px[y * w:(y + 1) * w] for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
            + chunk(b"PLTE", bytes(v for c in INKS for v in c)) + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


INDEX_SRC = "http://<ha-host>/local/eink/index.json"
INDEX_DEST = os.path.join(DEST_DIR, "index.json")


def pull_index():
    """index.json for the Edition page: exactly time, format and inspiration, short plain strings, an ISO time.
    Anything else is refused and the last good copy stays. Returns True if the published copy changed."""
    import json, re
    try:
        with urllib.request.urlopen(urllib.request.Request(INDEX_SRC, headers={"User-Agent": "workbench-eink-pull/1.0"}), timeout=30) as r:
            raw = r.read(4097)
    except OSError as e:
        print("eink-pull: index not fetched (%s)" % e); return False
    if len(raw) > 4096:
        print("eink-pull: index too large"); return False
    try:
        doc = json.loads(raw)
    except ValueError:
        print("eink-pull: index is not JSON"); return False
    ok = (isinstance(doc, dict) and set(doc) == {"time", "format", "inspiration"}
          and all(isinstance(v, str) and 0 < len(v) <= 120 and v.isprintable() for v in doc.values())
          and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}", doc["time"]))
    if not ok:
        print("eink-pull: index refused"); return False
    body = json.dumps(doc, ensure_ascii=False).encode()
    if os.path.exists(INDEX_DEST):
        with open(INDEX_DEST, "rb") as fh:
            if fh.read() == body:
                return False
    fd, tmp = tempfile.mkstemp(prefix=".index.", suffix=".json", dir=DEST_DIR)
    with os.fdopen(fd, "wb") as f:
        f.write(body)
    os.chmod(tmp, 0o644)
    os.replace(tmp, INDEX_DEST)
    print("eink-pull: index updated")
    return True


def push_if_needed():
    if not os.path.exists(DEST):
        return 0
    pull_index()
    files = [DEST] + ([INDEX_DEST] if os.path.exists(INDEX_DEST) else [])
    h = hashlib.sha256()
    for f in files:
        with open(f, "rb") as fh:
            h.update(fh.read())
    digest = h.hexdigest()
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as fh:
            if fh.read().strip() == digest:
                return 0
    r = subprocess.run(PUSH + files + ["deploy@<public-vm>:/eink/"], capture_output=True, text=True)
    if r.returncode != 0:
        fail("push: " + (r.stderr.strip()[:200] or "rsync failed"))
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        f.write(digest)
    print("eink-pull: pushed to the public site")
    return 0


if __name__ == "__main__":
    sys.exit(main())
