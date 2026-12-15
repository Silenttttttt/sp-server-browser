#!/usr/bin/env python3
"""Local backend for the Standard Procedures server browser.

Read-only: lists public Steam lobbies through steamlobbies.py (run as a short-lived subprocess so
this process never registers as the game with Steam) and joins via Steam's own steam://joinlobby
link. Never touches the game's files or memory. Serves the UI on 127.0.0.1 only and exits after
a few minutes with no open window."""
import json, os, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # works under python -I too
from steampaths import APPID  # noqa: E402
WEB = os.path.join(HERE, "web")
PORT = int(os.environ.get("SP_BROWSER_PORT", "7793"))
IDLE_EXIT = 180  # seconds without any request -> exit

state = {"last_req": time.time(), "cache": None, "cache_at": 0.0}
scan_lock = threading.Lock()


def scan():
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "steamlobbies.py"), "--json"],
                       capture_output=True, text=True, timeout=120)
    line = next((l for l in r.stdout.splitlines()[::-1] if l.startswith("{")), None)
    if line is None:
        err = [l for l in (r.stderr + r.stdout).splitlines() if "fail" in l.lower() or "error" in l.lower()]
        raise RuntimeError(err[-1] if err else "No data from Steam. Is Steam running and logged in?")
    return json.loads(line)


def lobbies(force):
    with scan_lock:  # one scan at a time; concurrent callers get the fresh result
        if force or not state["cache"] or time.time() - state["cache_at"] > 10:
            t0 = time.time()
            try:
                data = scan()
            except Exception as e:
                if not state["cache"]:
                    raise
                # keep showing the last good list instead of an empty error screen
                return {**state["cache"], "warning": str(e)}
            state.update(cache={"lobbies": data["lobbies"], "partial": data["failed"], "at": time.time(),
                                "took": round(time.time() - t0, 2)}, cache_at=time.time())
        return state["cache"]


def game_running():
    return subprocess.run(["pgrep", "-f", "[S]tandard_Procedures.exe"], capture_output=True).returncode == 0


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
        if self.path.startswith("/api/lobbies"):
            try:
                self._json(lobbies("force=1" in self.path))
            except Exception as e:
                self._json({"error": str(e)}, 502)
        elif self.path == "/api/status":
            self._json({"game_running": game_running(), "now": time.time()})
        else:
            super().do_GET()

    def do_POST(self):
        state["last_req"] = time.time()
        if self.headers.get("Origin", f"http://127.0.0.1:{PORT}") not in (f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            return self._json({"error": "bad origin"}, 403)
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/join":
            lid = int(body["id"])
            subprocess.Popen(["xdg-open", f"steam://joinlobby/{APPID}/{lid}"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._json({"ok": True, "launched_game": not game_running()})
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
            import extract_maps
            extract_maps.extract()
        except Exception as e:  # thumbnails are optional
            print("map thumbnails unavailable:", e, file=sys.stderr)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    threading.Thread(target=idle_watch, args=(srv,), daemon=True).start()
    srv.serve_forever()
