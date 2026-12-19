#!/usr/bin/env python3
"""Local backend for the Standard Procedures server browser (Windows + Linux).

Read-only: lists public Steam lobbies through steamlobbies.py (run as a short-lived subprocess so
this process never registers as the game with Steam) and joins via Steam's own steam://joinlobby
link. Never touches the game's files or memory. Serves the UI on 127.0.0.1 only and exits after
a few minutes with no open window."""
import json, os, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # works under python -I too
from steampaths import APPID, NO_WINDOW, game_running, open_url  # noqa: E402
import extract_maps  # noqa: E402

WEB = os.path.join(HERE, "web")
PORT = int(os.environ.get("SP_BROWSER_PORT", "7793"))
IDLE_EXIT = 180  # seconds without any request -> exit

state = {"last_req": time.time(), "cache": None, "cache_at": 0.0, "ver": (None, 0.0)}
scan_lock = threading.Lock()


def installed_version():
    """Installed game version, re-read when the .pck changes (a Steam update)."""
    try:
        pck = extract_maps.game_pck()
        mt = os.path.getmtime(pck)
        if state["ver"][1] != mt:
            state["ver"] = (extract_maps.game_version(pck), mt)
    except Exception:  # game not installed / unreadable: version checks just switch off
        return None
    return state["ver"][0]


def helper(*args):
    """Run steamlobbies.py and return its JSON object (the last stdout line starting with '{')."""
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "steamlobbies.py"), "--json", *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, **NO_WINDOW)
    line = next((l for l in r.stdout.splitlines()[::-1] if l.startswith("{")), None)
    if line is None:
        err = [l for l in (r.stderr + r.stdout).splitlines() if "fail" in l.lower() or "error" in l.lower()]
        raise RuntimeError(err[-1] if err else "No data from Steam. Is Steam running and logged in?")
    return json.loads(line)


def lobbies(force, max_tier=3, version=None):
    """version=None: every version; otherwise only lobbies on that version (much quicker to scan)."""
    with scan_lock:  # one Steam session at a time; concurrent callers get the fresh result
        c = state["cache"]
        covers = c and c["max_tier"] >= max_tier and c["version"] in (None, version)
        if force or not covers or time.time() - state["cache_at"] > 10:
            t0 = time.time()
            try:
                data = helper("--max-tier", str(max_tier), *(["--version", version] if version else []))
            except Exception as e:
                if not state["cache"]:
                    raise
                # keep showing the last good list instead of an empty error screen
                return {**state["cache"], "warning": str(e)}
            state.update(cache={"lobbies": data["lobbies"], "partial": data["failed"], "at": time.time(),
                                "took": round(time.time() - t0, 2), "max_tier": max_tier, "version": version},
                         cache_at=time.time())
        c = state["cache"]  # a wider cached scan also answers a narrower request
        return {**c, "lobbies": [l for l in c["lobbies"] if (l["tier"] is None or l["tier"] <= max_tier)
                                 and (not version or l["version"] == version)]}


def one_lobby(lid):
    lid = str(lid)
    with scan_lock:
        lob = helper("--lobby", str(lid))["lobby"]
        cache = state["cache"]
        if cache:  # keep the cached list in step, and keep the distance band from the last list scan
            old = next((l for l in cache["lobbies"] if l["id"] == lid), None)
            if lob is None:
                cache["lobbies"] = [l for l in cache["lobbies"] if l["id"] != lid]
            elif old:
                lob["tier"] = old["tier"]
                old.update(lob)
        return {"lobby": lob, "at": time.time()}


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WEB, **kw)

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        state["last_req"] = time.time()
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == "/api/lobbies":
                self._json(lobbies(q.get("force") == ["1"], min(3, max(0, int(q.get("range", ["3"])[0]))),
                                   q.get("ver", [""])[0][:20] or None))
            elif url.path == "/api/lobby":
                self._json(one_lobby(int(q["id"][0])))
            elif url.path == "/api/status":
                self._json({"game_running": game_running(), "version": installed_version(), "now": time.time()})
            else:
                super().do_GET()
        except Exception as e:
            self._json({"error": str(e)}, 502)

    def do_POST(self):
        state["last_req"] = time.time()
        if self.headers.get("Origin", f"http://127.0.0.1:{PORT}") not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            return self._json({"error": "bad origin"}, 403)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.path == "/api/join":
            was_running = game_running()
            open_url(f"steam://joinlobby/{APPID}/{int(body['id'])}")
            self._json({"ok": True, "launched_game": not was_running})
        elif self.path == "/api/profile":  # opens the player's profile in the Steam client
            open_url(f"steam://url/SteamIDPage/{int(body['id'])}")
            self._json({"ok": True})
        else:
            self._json({"error": "not found"}, 404)


def idle_watch(srv):
    while True:
        time.sleep(15)
        if time.time() - state["last_req"] > IDLE_EXIT:
            srv.shutdown()
            return


if __name__ == "__main__":
    if not os.path.isdir(os.path.join(WEB, "maps")):
        try:
            extract_maps.extract()
        except Exception as e:  # thumbnails are optional
            print("map thumbnails unavailable:", e, file=sys.stderr)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    threading.Thread(target=idle_watch, args=(srv,), daemon=True).start()
    srv.serve_forever()
