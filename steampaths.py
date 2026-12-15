"""Find the local Steam install, its libraries, the game, and a usable libsteam_api.so."""
import ctypes, glob, os, re

APPID = 3585490
STEAM_ROOTS = ["~/.local/share/Steam", "~/.steam/steam", "~/.steam/root",
               "~/.var/app/com.valvesoftware.Steam/.local/share/Steam"]


def steam_libraries():
    libs = []
    for root in STEAM_ROOTS:
        root = os.path.realpath(os.path.expanduser(root))
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            libs.append(root)
            libs += re.findall(r'"path"\s+"([^"]+)"', open(vdf, encoding="utf-8", errors="replace").read())
    out = []
    for p in libs:
        p = os.path.realpath(p)
        if p not in out and os.path.isdir(os.path.join(p, "steamapps")):
            out.append(p)
    return out


def game_dir():
    for lib in steam_libraries():
        acf = os.path.join(lib, "steamapps", f"appmanifest_{APPID}.acf")
        if os.path.isfile(acf):
            m = re.search(r'"installdir"\s+"([^"]+)"', open(acf, encoding="utf-8", errors="replace").read())
            if m:
                d = os.path.join(lib, "steamapps", "common", m.group(1))
                if os.path.isdir(d):
                    return d
    return None


NEEDED = ["SteamAPI_InitFlat", "SteamAPI_ManualDispatch_Init", "SteamAPI_SteamMatchmaking_v009"]


def _usable(path):
    try:
        lib = ctypes.CDLL(path)
        return all(hasattr(lib, s) for s in NEEDED)
    except OSError:
        return False


def find_steam_api(here):
    """libsteam_api.so is Valve's redistributable, so it isn't shipped here; borrow one from any
    installed native Linux game (or point SP_STEAM_API at one / drop it next to this file)."""
    cands = [os.environ.get("SP_STEAM_API", ""), os.path.join(here, "libsteam_api.so")]
    for lib in steam_libraries():
        cands += sorted(glob.glob(os.path.join(lib, "steamapps", "common", "*", "**", "libsteam_api.so"), recursive=True),
                        key=os.path.getmtime, reverse=True)
    for c in cands:
        if c and os.path.isfile(c) and _usable(c):
            return c
    raise RuntimeError("No usable 64-bit libsteam_api.so found. Install any native Linux Steam game that ships one, "
                       "or download the Steamworks SDK and set SP_STEAM_API=/path/to/redistributable_bin/linux64/libsteam_api.so")
