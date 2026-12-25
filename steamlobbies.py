"""Read-only Steam lobby lister for Standard Procedures (appid 3585490).
Uses the public Steam matchmaking API only; never touches game files."""
import ctypes as C, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)  # works under python -I too
from steampaths import APPID, find_steam_api  # noqa: E402

TIERS = ["Close", "Region", "Far", "World"]  # Steam distance filters 0..3


# Game 1.0.8 stopped storing free text in lobby data: mode_name / level_name are indices into the game's
# Globals.gamemode_references / level_references (0 = none picked), status is the round number (-1 = not
# started). Same order as the game's lists (res://tools/autoload/globals.gd, 1.0.8).
MODES = {1: "HOSTAGE", 2: "VIP", 3: "TEAM DEATHMATCH", 4: "ARENA", 5: "UNDERCOVER", 6: "FREEPLAY"}
LEVELS = {1: "Street", 2: "District", 3: "Pipes", 4: "Firm"}


def _index(v):
    v = (v or "").strip()
    return int(v) if v.lstrip("-").isdigit() else None


def _decode_mode(v):
    i = _index(v)
    if i is None:
        return v or ""          # pre-1.0.8 lobby: already a name
    return MODES.get(i, f"MODE {i}" if i > 0 else "")


def _decode_level(v):
    i = _index(v)
    if i is None:
        return v or ""
    return LEVELS.get(i, f"Map {i}" if i > 0 else "")


def _decode_status(v):
    i = _index(v)
    if i is None:
        return v or ""
    return "NOT STARTED" if i < 0 else f"ROUND {i}"   # the game's own lobby list shows exactly this


class CallbackMsg(C.Structure):
    _fields_ = [("user", C.c_int32), ("id", C.c_int), ("param", C.c_void_p), ("size", C.c_int)]


class CallCompleted(C.Structure):
    _fields_ = [("call", C.c_uint64), ("cb", C.c_int), ("size", C.c_uint32)]


class LobbyDataUpdate(C.Structure):
    _fields_ = [("lobby", C.c_uint64), ("member", C.c_uint64), ("success", C.c_uint8)]


class FriendGameInfo(C.Structure):
    _fields_ = [("gameid", C.c_uint64), ("ip", C.c_uint32), ("gport", C.c_uint16),
                ("qport", C.c_uint16), ("lobby", C.c_uint64)]


# 1.0.4 lobby tags. The game publishes them as tags="rp,comp,mic," (short codes, trailing comma).
# "enemy" is the code for Experts Only: the other four codes match their names, and it is the only one left.
TAGS = {"rp": "Roleplay Encouraged", "comp": "Competitive", "friendly": "Beginner Friendly",
        "enemy": "Experts Only", "mic": "Microphone Required"}


def _tags(data):
    """Lobby tags as display names (unknown future codes are passed through as-is)."""
    codes = [c.strip() for c in (data.get("tags") or "").split(",") if c.strip()]
    return list(dict.fromkeys(TAGS.get(c.lower(), c) for c in codes))


def _custom_maps(raw):
    """1.0.3+: custom_maps is JSON like [["Last Stop","1c5a70044650"], ...] -> list of names."""
    if not raw:
        return []
    try:
        return [m[0] if isinstance(m, list) else str(m) for m in json.loads(raw)]
    except (ValueError, TypeError, IndexError):
        return [raw]


class Steam:
    def __init__(self):
        os.environ["SteamAppId"] = os.environ["SteamGameId"] = str(APPID)
        L = C.CDLL(find_steam_api(HERE))
        def f(name, res, *args):
            fn = getattr(L, name); fn.restype = res; fn.argtypes = list(args); return fn
        P, U64 = C.c_void_p, C.c_uint64
        self.init = f("SteamAPI_InitFlat", C.c_int, C.c_char_p)
        self.shutdown = f("SteamAPI_Shutdown", None)
        err = C.create_string_buffer(1024)
        r = self.init(err)
        if r != 0:
            raise RuntimeError(f"Steam init failed ({r}): {err.value.decode(errors='replace')} - is Steam running?")
        f("SteamAPI_ManualDispatch_Init", None)()
        user = next((n for n in ("SteamAPI_SteamUser_v023", "SteamAPI_SteamUser_v022", "SteamAPI_SteamUser_v021") if hasattr(L, n)), None)
        if user and hasattr(L, "SteamAPI_ISteamUser_BLoggedOn") and \
                not f("SteamAPI_ISteamUser_BLoggedOn", C.c_bool, P)(f(user, P)()):
            self.shutdown()
            raise RuntimeError("Steam is offline (not logged on to Steam's servers). "
                               "Open Steam and go online, or log in again if your account was used elsewhere.")
        self.pipe = f("SteamAPI_GetHSteamPipe", C.c_int32)()
        self.run_frame = f("SteamAPI_ManualDispatch_RunFrame", None, C.c_int32)
        self.next_cb = f("SteamAPI_ManualDispatch_GetNextCallback", C.c_bool, C.c_int32, C.POINTER(CallbackMsg))
        self.free_cb = f("SteamAPI_ManualDispatch_FreeLastCallback", None, C.c_int32)
        self.get_result = f("SteamAPI_ManualDispatch_GetAPICallResult", C.c_bool, C.c_int32, U64, P, C.c_int, C.c_int, C.POINTER(C.c_bool))
        self.mm = f("SteamAPI_SteamMatchmaking_v009", P)()
        self.fr = f(next(n for n in ("SteamAPI_SteamFriends_v018", "SteamAPI_SteamFriends_v017") if hasattr(L, n)), P)()
        self.dist = f("SteamAPI_ISteamMatchmaking_AddRequestLobbyListDistanceFilter", None, P, C.c_int)
        self.strf = f("SteamAPI_ISteamMatchmaking_AddRequestLobbyListStringFilter", None, P, C.c_char_p, C.c_char_p, C.c_int)
        self.count = f("SteamAPI_ISteamMatchmaking_AddRequestLobbyListResultCountFilter", None, P, C.c_int)
        self.request = f("SteamAPI_ISteamMatchmaking_RequestLobbyList", U64, P)
        self.request_data = f("SteamAPI_ISteamMatchmaking_RequestLobbyData", C.c_bool, P, U64)
        self.by_index = f("SteamAPI_ISteamMatchmaking_GetLobbyByIndex", U64, P, C.c_int)
        self.members = f("SteamAPI_ISteamMatchmaking_GetNumLobbyMembers", C.c_int, P, U64)
        self.limit = f("SteamAPI_ISteamMatchmaking_GetLobbyMemberLimit", C.c_int, P, U64)
        self.data_count = f("SteamAPI_ISteamMatchmaking_GetLobbyDataCount", C.c_int, P, U64)
        self.data_by_index = f("SteamAPI_ISteamMatchmaking_GetLobbyDataByIndex", C.c_bool, P, U64, C.c_int, C.c_char_p, C.c_int, C.c_char_p, C.c_int)
        self.friend_count = f("SteamAPI_ISteamFriends_GetFriendCount", C.c_int, P, C.c_int)
        self.friend_by_index = f("SteamAPI_ISteamFriends_GetFriendByIndex", U64, P, C.c_int, C.c_int)
        self.friend_game = f("SteamAPI_ISteamFriends_GetFriendGamePlayed", C.c_bool, P, U64, C.POINTER(FriendGameInfo))
        self.friend_name = f("SteamAPI_ISteamFriends_GetFriendPersonaName", C.c_char_p, P, U64)

    def _wait(self, call, timeout=2.0):  # Steam answers in ~0.25 s; a dropped request is retried sooner
        """Pump callbacks until our LobbyMatchList_t (id 510) arrives; returns lobby count."""
        end = time.time() + timeout
        while time.time() < end:
            self.run_frame(self.pipe)
            msg = CallbackMsg()
            while self.next_cb(self.pipe, C.byref(msg)):
                try:
                    if msg.id == 703:  # SteamAPICallCompleted_t
                        done = CallCompleted.from_address(msg.param)
                        if done.call == call:
                            out, failed = C.c_uint32(), C.c_bool()
                            if self.get_result(self.pipe, call, C.byref(out), 4, 510, C.byref(failed)) and not failed.value:
                                return out.value
                            raise RuntimeError("lobby list request failed")
                finally:
                    self.free_cb(self.pipe)
            time.sleep(0.02)
        raise TimeoutError("Steam did not answer the lobby list request")

    def _s(self, b):
        return (b or b"").decode("utf-8", errors="replace")

    def lobby_info(self, lid):
        d = {}
        for i in range(self.data_count(self.mm, lid)):
            k, v = C.create_string_buffer(256), C.create_string_buffer(8192)
            if self.data_by_index(self.mm, lid, i, k, 256, v, 8192):
                d[self._s(k.value)] = self._s(v.value)
        return d

    def friends_by_lobby(self):
        out = {}
        for i in range(self.friend_count(self.fr, 4)):
            fid = self.friend_by_index(self.fr, i, 4)
            g = FriendGameInfo()
            if self.friend_game(self.fr, fid, C.byref(g)) and g.lobby:
                out.setdefault(g.lobby, []).append((self._s(self.friend_name(self.fr, fid)), str(fid)))
        return out

    CAP = 50  # Steam returns at most 50 lobbies per request
    # 1.0.8+ lobbies store mode/level as indices and status as a round number (see _decode below);
    # older lobbies still store the names, so both forms are seeds.
    SPLIT = [("mode_name", [str(i) for i in MODES] + list(MODES.values()) + ["___"]),
             ("level_name", [str(i) for i in LEVELS] + list(LEVELS.values()) + ["___"]),
             ("status", ["-1"] + [str(i) for i in range(0, 26)] + ["NOT STARTED", "LIVE JOIN"] + [f"ROUND {i}" for i in range(1, 26)]),
             ("password_protected", ["true", "false"]),
             ("version", ["1.0.8", "1.0.7", "1.0.6", "1.0.5", "1.0.4", "1.0.3", "1.0.2"])]

    def _query(self, tier, filters):
        for _attempt in range(3):  # Steam occasionally drops a lobby-list request; just ask again
            # filters are consumed by each request, so they're re-applied on every attempt
            self.dist(self.mm, tier)
            self.count(self.mm, self.CAP)
            for k, v, cmp in filters:
                self.strf(self.mm, k.encode(), v.encode(), cmp)
            try:
                n = self._wait(self.request(self.mm))
            except TimeoutError:
                continue
            return [self.by_index(self.mm, i) for i in range(n)]
        self.failed += 1
        return None

    def _collect(self, tier, filters, depth, out):
        ids = self._query(tier, filters)
        if ids is None:  # gave up on this slice; keep what the other slices found
            return
        for lid in ids:
            out.setdefault(lid, (tier, self.lobby_info(lid)))
        if len(ids) < self.CAP - 5 or depth >= len(self.SPLIT):
            return
        # Hit the cap: split this slice by one lobby key (each value + "none of them") and recurse.
        key, seeds = self.SPLIT[depth]
        # Only values actually seen in this slice: empty seed queries each cost a round trip, and the
        # NotEqual "rest" query below still catches any value we didn't see.
        seen = [d.get(key, "") for lid in ids for d in [out[lid][1]] if d.get(key)]
        values = list(dict.fromkeys(seen or seeds))
        for v in values:
            self._collect(tier, filters + [(key, v, 0)], depth + 1, out)          # 0 = Equal
        self._collect(tier, filters + [(key, v, 3) for v in values], depth + 1, out)  # 3 = NotEqual

    def scan(self, max_tier=3, version=None):
        """Query each distance band up to max_tier (0 Close .. 3 World); a lobby's tier is the closest band
        it shows up in. Each band includes the closer ones, and World is by far the biggest (and slowest).
        version: only lobbies on that game version (fewer results -> fewer split queries -> faster)."""
        found, self.failed = {}, 0
        base = [("version", version, 0)] if version else []
        for tier in range(max_tier + 1):
            self._collect(tier, base, 0, found)
        if not found and self.failed:
            raise TimeoutError("Steam did not answer the lobby list request")
        friends = self.friends_by_lobby()
        return [self._entry(lid, tier, data, friends) for lid, (tier, data) in found.items()]

    def _entry(self, lid, tier, data, friends):
        limit = self.limit(self.mm, lid)
        return {
            "id": str(lid),  # 64-bit Steam IDs don't survive as JSON numbers in JavaScript
            "tier": tier, "data": data,
            "name": data.get("name", ""), "mode": _decode_mode(data.get("mode_name", "")),
            "level": _decode_level(data.get("level_name", "")),
            "status": _decode_status(data.get("status") or data.get("Status", "")),  # 1.0.2 lobbies used "Status"
            "version": data.get("version", ""),
            "time_left": data.get("time_left", ""),  # 1.0.3+: "m:ss" left in the current round, "?" if unknown
            "custom_maps": _custom_maps(data.get("custom_maps")),
            "tags": _tags(data),
            "locked": data.get("password_protected", "").lower() == "true",
            # 1.0.2: hosts can tag a lobby modded (key=SP_modded); the game also treats > 8 slots as modded
            "modded": data.get("key") == "SP_modded" or limit > 8,
            "members": self.members(self.mm, lid), "limit": limit,
            "friends": [n for n, _ in friends.get(lid, [])],
            "friend_ids": [i for _, i in friends.get(lid, [])],  # for "View profile" (Steam IDs as strings)
        }

    def refresh_one(self, lid, timeout=5.0):
        """Re-read one lobby (RequestLobbyData -> LobbyDataUpdate_t, callback 505).
        Returns the lobby dict (tier=None: unknown without a list query) or None if it's gone."""
        if not self.request_data(self.mm, lid):
            return None
        end = time.time() + timeout
        while time.time() < end:
            self.run_frame(self.pipe)
            msg = CallbackMsg()
            while self.next_cb(self.pipe, C.byref(msg)):
                try:
                    if msg.id == 505:
                        upd = LobbyDataUpdate.from_address(msg.param)
                        if upd.lobby == lid and upd.member == lid:
                            if not upd.success:
                                return None
                            return self._entry(lid, None, self.lobby_info(lid), self.friends_by_lobby())
                finally:
                    self.free_cb(self.pipe)
            time.sleep(0.02)
        raise TimeoutError("Steam did not answer the lobby data request")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to cp1252
    s = Steam()
    try:
        if "--lobby" in sys.argv:
            one = s.refresh_one(int(sys.argv[sys.argv.index("--lobby") + 1]))
        else:
            arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None  # noqa: E731
            lobbies = s.scan(int(arg("--max-tier") or 3), arg("--version"))
    finally:
        s.shutdown()  # release the app registration right away so the real game can launch/join freely
    if "--lobby" in sys.argv:
        json.dump({"lobby": one}, sys.stdout)
    elif "--json" in sys.argv:
        json.dump({"lobbies": lobbies, "failed": s.failed}, sys.stdout)
    else:
        for l in sorted(lobbies, key=lambda l: (l["tier"], -l["members"])):
            print(f'{TIERS[l["tier"]]:6} {l["members"]:>2}/{l["limit"]:<2} {"L" if l["locked"] else " "} '
                  f'{l["name"][:30]:30} {l["mode"]:>12} {l["level"]:10} {l["status"]:12} v{l["version"]} {",".join(l["friends"])}')
