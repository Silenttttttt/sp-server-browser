"""Copy the map thumbnails out of YOUR installed game (read-only) into web/maps/.
They're the game's art, so they aren't committed to this repo."""
import os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from steampaths import game_dir  # noqa: E402
MAPS = ["street", "firm", "district", "pipes"]


def pck_index(path):
    f = open(path, "rb")
    magic, fmt, _ma, _mi, _pa, _flags, base, diroff = struct.unpack("<4sIIIIIQQ", f.read(40))
    if magic != b"GDPC":
        raise ValueError("not a Godot pck")
    f.seek(diroff)
    (n,) = struct.unpack("<I", f.read(4))
    for _ in range(n):
        (ln,) = struct.unpack("<I", f.read(4))
        name = f.read(ln).rstrip(b"\0").decode()
        off, size = struct.unpack("<QQ", f.read(16))
        f.read(20)  # md5 + flags
        yield name, off + base, size


def game_pck():
    """Path of the installed game's .pck, or None."""
    gd = game_dir()
    return next((os.path.join(gd, p) for p in sorted(os.listdir(gd)) if p.endswith(".pck")), None) if gd else None


def game_version(pck=None):
    """The installed game's version (application/config/version in the pck's project.binary), or None."""
    pck = pck or game_pck()
    if not pck:
        return None
    for name, off, size in pck_index(pck):
        if name == "project.binary":
            with open(pck, "rb") as f:
                f.seek(off)
                m = re.search(rb"application/config/version.{4,16}?([0-9][0-9A-Za-z.\-]*)\0", f.read(size), re.S)
            return m.group(1).decode() if m else None
    return None


def extract(out_dir=os.path.join(HERE, "web", "maps")):
    pck = game_pck()
    if not pck:
        print("Standard Procedures install not found; map thumbnails skipped", file=sys.stderr)
        return 0
    os.makedirs(out_dir, exist_ok=True)
    got = 0
    with open(pck, "rb") as f:
        for name, off, size in pck_index(pck):
            m = re.fullmatch(r"\.godot/imported/(%s)\.png-[0-9a-f]+\.ctex" % "|".join(MAPS), name)
            if not m:
                continue
            f.seek(off)
            blob = f.read(size)
            i = blob.find(b"RIFF")  # Godot ctex embeds a lossless WebP; keep only the first (full-size) mip
            if i < 0:
                continue
            (riff,) = struct.unpack("<I", blob[i + 4:i + 8])
            open(os.path.join(out_dir, m.group(1) + ".webp"), "wb").write(blob[i:i + 8 + riff])
            got += 1
    return got


if __name__ == "__main__":
    print(f"extracted {extract()} map thumbnails")
