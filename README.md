# Standard Procedures Server Browser

A better lobby browser for [Standard Procedures](https://store.steampowered.com/app/3585490/) on Linux, running **outside the game**.

![screenshot](docs/screenshot.png)

**It doesn't mod the game.** It never touches the game's files or memory. It asks Steam for the game's public lobby list, the same request the in-game menu makes, and joins through Steam's own `steam://joinlobby` link. The game can't tell it exists.

## Features

- **Every lobby.** Steam returns at most 50 lobbies per request, so the in-game list stops at 50. This browser splits the search by distance, mode, map and status, so it usually finds 150+.
- **Distance.** Each lobby is tagged with the Steam region band its host falls into: Close, Region, Far or World, colour-coded with signal bars.
- **Quick join.** Picks the best open lobby for you and joins it. It prefers friends, closer hosts, busier games and matches that are early.
- **Filters:** search, plus distance, mode, map and language buttons with counts. You can also hide full or password lobbies, show only lobbies that haven't started, show only favorites, and set a minimum player count.
- **Friends** in a lobby are highlighted and listed first.
- **Favorites** (★), per-lobby **hide**, and **alert me when a slot opens** for full lobbies, with a beep and a notification.
- Player changes since the last refresh (▲/▼), a **NEW** tag, and the lobby's raw data.
- Auto-refresh with a countdown, plus a manual Refresh button.
- Keyboard: `/` search · `R` refresh · `↑`/`↓` select · `Enter` join · `F` favorite · `Q` quick join · `Esc` clear.

### About "ping"

Steam lobbies don't publish anything you can measure a real ping from, and the game doesn't add any. The distance band is the closest thing available: Steam already sorts lobbies into these bands for matchmaking. As a rough guide, Close is under 50 ms, Region is 50–100 ms, Far is 100–200 ms, and World is over 200 ms.

## Install

Requirements: Linux, Steam running and logged in, Python 3.9+, and a Chromium-based browser (Brave, Chromium, Chrome, Edge or Vivaldi). Nothing to `pip install`.

```sh
git clone https://github.com/Silenttttttt/sp-server-browser
cd sp-server-browser
./install.sh      # adds `sp-browser` to ~/.local/bin and an app-menu entry
sp-browser
```

`sp-browser` starts a small local server (`127.0.0.1:7793`, never exposed to the network) and opens the UI as an app window. The server shuts itself down a few minutes after you close the window.

**`libsteam_api.so`:** Valve's Steam API library can't be redistributed, so it isn't included here. The browser borrows a copy from any native Linux game you already have installed through Steam (RimWorld, Oxygen Not Included and so on). If you don't have one, download the [Steamworks SDK](https://partner.steamgames.com/downloads/steamworks_sdk.zip) and set `SP_STEAM_API=/path/to/sdk/redistributable_bin/linux64/libsteam_api.so`.

**Map thumbnails** are read from your own installed copy of the game on first run (read-only), so the game's art isn't redistributed either.

While a refresh runs, Steam may show you as "playing" Standard Procedures for a few seconds. Each scan runs in a short-lived helper process that disconnects from Steam as soon as it finishes.

## Linux game tips (Proton)

- **Crash while loading a level** (a "Wine C++ Runtime Library … vkd3d … alignment" popup): the game defaults to DirectX 12, which Proton translates through vkd3d-proton. Run it on Vulkan instead with the launch option `%command% --rendering-driver vulkan`.
- **Stutter on Ryzen CPUs with two CCDs** (for example 7900X, 7950X, 9900X, 9950X): pin the game to one CCD. Its main thread is the bottleneck, and moving between CCDs costs cache. Check which cores share an L3 cache with `cat /sys/devices/system/cpu/cpu0/cache/index3/shared_cpu_list`, then use `taskset -c 0-5,12-17 %command% --rendering-driver vulkan` with your own core list.

## Files

| File | What it does |
|---|---|
| `steamlobbies.py` | Talks to the Steam API through `ctypes`. Runs as a short-lived subprocess. Also works as a CLI: `python3 steamlobbies.py` |
| `server.py` | Local HTTP backend: lobby cache, join, game-running status |
| `web/index.html` | The whole UI (no build step, no external requests). `#demo` shows made-up lobbies |
| `steampaths.py` | Finds Steam libraries, the game and `libsteam_api.so` |
| `extract_maps.py` | Pulls map thumbnails out of your installed game's `.pck` |

## License

MIT. Not affiliated with the developers of Standard Procedures or with Valve.
