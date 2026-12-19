# Standard Procedures Server Browser

A better lobby browser for [Standard Procedures](https://store.steampowered.com/app/3585490/) on **Windows and Linux**, running **outside the game**.

![screenshot](docs/screenshot.png)

**It doesn't mod the game.** It never touches the game's files or memory. It asks Steam for the game's public lobby list, the same request the in-game menu makes, and joins through Steam's own `steam://joinlobby` link. The game can't tell it exists.

## Features

- **Every lobby.** Steam returns at most 50 lobbies per request, so the in-game list stops at 50. This browser splits the search by distance, mode, map and status, so it usually finds 150+.
- **Fast refresh.** By default it searches Close to Far and only your game version, which takes about 1 second. Worldwide or all versions take a few seconds more (Steam answers each request in about 0.25 s, and big lists need more requests).
- **Distance.** Each lobby is tagged with the Steam region band its host falls into: Close, Region, Far or World, colour-coded with signal bars.
- **Quick join.** Picks the best open lobby for you and joins it. It prefers friends, closer hosts, busier games and matches that are early.
- **Filters:** search, plus distance, mode, map and language buttons with counts. You can also hide full or password lobbies, show only lobbies that haven't started, show only favorites, and set a minimum player count.
- **Modded lobbies** (game 1.0.2+) get a 🔧 MODDED tag, either because the host tagged the lobby or because it has more than 8 slots (the same rule the game uses). There's a "Hide modded lobbies" filter, and Quick join skips them.
- **Game version.** Shows your installed version (read from the game's files) and each lobby's version. Lobbies on another version are flagged and hidden by default ("Only my game version"), since joining them usually fails. There's also a version filter.
- **Round timer** (game 1.0.3+): time left in the current round, counting down live. Hostage lobbies past round 15 get a **DESPERATION** tag (attack/defense rounds). Lobbies with **custom maps** are tagged and list them in the details panel, and the map names are searchable.
- **Lobby tags** (game 1.0.4+): Roleplay Encouraged, Competitive, Beginner Friendly, Experts Only and Microphone Required show on each lobby, and the Tags filter keeps lobbies that have every tag you pick (the same rule as the game's filter).
- **Friends** in a lobby are highlighted and listed first. Click a friend's name in the details panel to open their Steam profile.
- **Favorites** (★), per-lobby **hide**, and **alert me when a slot opens** for full lobbies, with a beep and a notification.
- Player changes since the last refresh (▲/▼), a **NEW** tag, and the lobby's raw data.
- Auto-refresh with a countdown, plus a manual Refresh button. **Refresh a single lobby** from its detail panel; the open lobby also updates by itself every 8 seconds.
- Keyboard: `/` search · `R` refresh · `↑`/`↓` select · `Enter` join · `F` favorite · `Q` quick join · `Esc` clear.

### About "ping"

Steam lobbies don't publish anything you can measure a real ping from, and the game doesn't add any. The distance band is the closest thing available: Steam already sorts lobbies into these bands for matchmaking. As a rough guide, Close is under 50 ms, Region is 50–100 ms, Far is 100–200 ms, and World is over 200 ms.

## Install

You need Steam running and logged in, Python 3.9 or newer, and ideally a Chromium-based browser (Edge, Chrome, Brave, Chromium or Vivaldi) for the app window. Without one it opens in your default browser. Nothing to `pip install`.

### Windows

1. Install Python from [python.org](https://www.python.org/downloads/) and tick **"Add python.exe to PATH"**.
2. Download this repo (**Code → Download ZIP**, then extract it) or `git clone` it.
3. Double-click **`sp-browser.cmd`**.
   To get a Start Menu entry, run `powershell -ExecutionPolicy Bypass -File install.ps1` once.

On Windows it uses the `steam_api64.dll` that ships with the game, so there's nothing else to set up. It opens in Edge, which every Windows install has.

### Linux

```sh
git clone https://github.com/Silenttttttt/sp-server-browser
cd sp-server-browser
./install.sh      # adds `sp-browser` to ~/.local/bin and an app-menu entry
sp-browser
```

On Linux the game runs through Proton, so it only has a Windows DLL. The browser instead borrows `libsteam_api.so` from any native Linux game you have installed through Steam (RimWorld, Oxygen Not Included and so on). If you don't have one, download the [Steamworks SDK](https://partner.steamgames.com/downloads/steamworks_sdk.zip) and set `SP_STEAM_API=/path/to/sdk/redistributable_bin/linux64/libsteam_api.so`.

### How it runs

The launcher starts a small local server (`127.0.0.1:7793`, never exposed to the network) and opens the UI as an app window. The server shuts itself down a few minutes after you close the window. Valve's Steam API library and the game's map thumbnails are read from your own installs (read-only), and neither is redistributed here.

While a refresh runs, Steam may show you as "playing" Standard Procedures for a few seconds. Each scan runs in a short-lived helper process that disconnects from Steam as soon as it finishes.

## Linux game tips (Proton)

- **Crash while loading a level** (a "Wine C++ Runtime Library … vkd3d … alignment" popup): the game defaults to DirectX 12, which Proton translates through vkd3d-proton. Run it on Vulkan instead with the launch option `%command% --rendering-driver vulkan`.
- **Stutter on Ryzen CPUs with two CCDs** (for example 7900X, 7950X, 9900X, 9950X): pin the game to one CCD. Its main thread is the bottleneck, and moving between CCDs costs cache. Check which cores share an L3 cache with `cat /sys/devices/system/cpu/cpu0/cache/index3/shared_cpu_list`, then use `taskset -c 0-5,12-17 %command% --rendering-driver vulkan` with your own core list.

## Files

| File | What it does |
|---|---|
| `steamlobbies.py` | Talks to the Steam API through `ctypes`. Runs as a short-lived subprocess. Also works as a CLI: `python3 steamlobbies.py`, or `--lobby ID --json` for one lobby |
| `server.py` | Local HTTP backend: lobby cache, join, game-running status |
| `web/index.html` | The whole UI (no build step, no external requests). `#demo` shows made-up lobbies |
| `steampaths.py` | Platform glue: finds Steam (registry on Windows), libraries, the game and the Steam API library; opens URLs; checks whether the game is running |
| `launch.py` | Cross-platform launcher (`sp-browser` on Linux, `sp-browser.cmd` on Windows) |
| `extract_maps.py` | Pulls map thumbnails out of your installed game's `.pck` |

## License

MIT. Not affiliated with the developers of Standard Procedures or with Valve.
