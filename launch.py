#!/usr/bin/env python3
"""Start the local backend if it isn't running, then open the UI as an app window (Windows + Linux)."""
import json, os, shutil, subprocess, sys, time, urllib.request, webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from steampaths import NO_WINDOW, WINDOWS  # noqa: E402

PORT = int(os.environ.get("SP_BROWSER_PORT", "7793"))
URL = f"http://127.0.0.1:{PORT}/"
DATA = os.path.join(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or
                    os.path.expanduser("~/.local/share"), "sp-server-browser")


def up():
    try:
        urllib.request.urlopen(URL + "api/status", timeout=1)
        return True
    except OSError:
        return False


def start_server():
    os.makedirs(DATA, exist_ok=True)
    log = open(os.path.join(DATA, "server.log"), "ab")
    py = sys.executable
    if WINDOWS and py.lower().endswith("python.exe") and os.path.exists(py[:-10] + "pythonw.exe"):
        py = py[:-10] + "pythonw.exe"  # no console window for the background server
    flags = {"creationflags": 0x00000008 | 0x00000200 | 0x08000000} if WINDOWS else {"start_new_session": True}
    subprocess.Popen([py, "-I", os.path.join(HERE, "server.py")], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                     env={**os.environ, "SP_BROWSER_PORT": str(PORT)}, **flags)  # DETACHED | NEW_GROUP | NO_WINDOW
    for _ in range(100):
        if up():
            return
        time.sleep(0.1)


def browsers():
    if WINDOWS:
        roots = [os.environ.get(v, "") for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
        rel = [r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe",
               r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Vivaldi\Application\vivaldi.exe"]
        return [os.path.join(r, p) for p in rel for r in roots if r and os.path.isfile(os.path.join(r, p))]
    names = ["brave", "brave-browser", "chromium", "chromium-browser", "google-chrome-stable", "google-chrome",
             "microsoft-edge-stable", "vivaldi"]
    return [shutil.which(n) for n in names if shutil.which(n)]


def quiet_brave(profile):
    """Brave shows an analytics notice in new profiles; pre-acknowledge it for this app-only profile."""
    p = os.path.join(profile, "Local State")
    os.makedirs(profile, exist_ok=True)
    try:
        d = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    b = d.setdefault("brave", {})
    b.setdefault("p3a", {}).update(enabled=False, notice_acknowledged=True)
    b.setdefault("stats", {})["reporting_enabled"] = False
    json.dump(d, open(p, "w", encoding="utf-8"))


def main():
    if not up():
        start_server()
    profile = os.path.join(DATA, "profile")
    for exe in browsers():
        if "brave" in os.path.basename(exe).lower():
            quiet_brave(profile)
        subprocess.Popen([exe, f"--user-data-dir={profile}", f"--app={URL}", "--class=sp-browser",
                          "--window-size=1500,880", "--no-first-run", "--no-default-browser-check"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NO_WINDOW)
        return
    webbrowser.open(URL)  # no Chromium-based browser: use the default one


if __name__ == "__main__":
    main()
