"""Platform glue: find Steam, its libraries, the game, a usable Steam API library; open URLs;
check whether the game is running. Works on Windows and Linux (and best-effort macOS)."""
import ctypes, glob, os, re, subprocess, sys

APPID = 3585490
GAME_EXE = "Standard_Procedures.exe"
WINDOWS = os.name == "nt"
MAC = sys.platform == "darwin"
API_NAME = "steam_api64.dll" if WINDOWS else "libsteam_api.dylib" if MAC else "libsteam_api.so"
# Never let helper processes flash a console window on Windows.
NO_WINDOW = {"creationflags": 0x08000000} if WINDOWS else {}  # CREATE_NO_WINDOW


def steam_roots():
    roots = []
    if WINDOWS:
        import winreg
        for hive, key, val in [(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                               (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
                               (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath")]:
            try:
                with winreg.OpenKey(hive, key) as k:
                    roots.append(winreg.QueryValueEx(k, val)[0])
            except OSError:
                pass
        roots += [os.path.expandvars(r"%ProgramFiles(x86)%\Steam"), os.path.expandvars(r"%ProgramFiles%\Steam")]
    elif MAC:
        roots.append("~/Library/Application Support/Steam")
    else:
        roots += ["~/.local/share/Steam", "~/.steam/steam", "~/.steam/root",
                  "~/.var/app/com.valvesoftware.Steam/.local/share/Steam"]
    return list(dict.fromkeys(os.path.realpath(os.path.expanduser(r)) for r in roots))


def steam_libraries():
    libs = []
    for root in steam_roots():
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            libs.append(root)
            text = open(vdf, encoding="utf-8", errors="replace").read()
            libs += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', text)]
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
            if m and os.path.isdir(d := os.path.join(lib, "steamapps", "common", m.group(1))):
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
    """Valve's Steam API library isn't redistributable, so it isn't shipped here. On Windows the game
    itself ships steam_api64.dll; on Linux any installed native game's libsteam_api.so works.
    SP_STEAM_API or a copy next to this file overrides both."""
    cands = [os.environ.get("SP_STEAM_API", ""), os.path.join(here, API_NAME)]
    gd = game_dir()
    if gd:
        cands.append(os.path.join(gd, API_NAME))
    for lib in steam_libraries():
        cands += sorted(glob.glob(os.path.join(lib, "steamapps", "common", "*", "**", API_NAME), recursive=True),
                        key=os.path.getmtime, reverse=True)
    for c in cands:
        if c and os.path.isfile(c) and _usable(c):
            return c
    hint = ("Is Standard Procedures installed through Steam?" if WINDOWS else
            "Install any native Linux Steam game that ships one, or download the Steamworks SDK and set "
            "SP_STEAM_API=/path/to/redistributable_bin/linux64/libsteam_api.so")
    raise RuntimeError(f"No usable {API_NAME} found. {hint}")


def open_url(url):
    if WINDOWS:
        os.startfile(url)
    else:
        subprocess.Popen(["open" if MAC else "xdg-open", url], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def game_running():
    if WINDOWS:
        r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {GAME_EXE}", "/NH"], capture_output=True, text=True, **NO_WINDOW)
        return GAME_EXE.lower() in r.stdout.lower()
    # Linux: the game runs under Proton, so match the .exe in any process's command line.
    for pid in os.listdir("/proc") if os.path.isdir("/proc") else []:
        if pid.isdigit():
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    if GAME_EXE.encode() in f.read():
                        return True
            except OSError:
                pass
    if not os.path.isdir("/proc"):  # macOS
        return subprocess.run(["pgrep", "-f", GAME_EXE], capture_output=True).returncode == 0
    return False
