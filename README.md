# pygame_pathfinding

Implementation and visualization of A* pathfinding algorithm.

main.py drives a pygame window through which the pathfinding simulation may be controlled and reset.

Generic A* implementation has been extended to account for variable terrain cost and portal movement.

Optimal pathing (presumably) through multiple portals is possible due to modifications to the A* heuristic calculation, although runtime complexity suffers as the number of portals increases.

Numba implementation, further logical improvements, and reducing the need for duplicate heuristic calculations could further improve runtime.

## Dependencies

-- numpy
-- pygame-ce (the web build uses pygame-ce; plain pygame 2.5.1 also works on desktop)
-- pygbag (only to build the web version)

Install into a virtual environment kept **outside** this folder (pygbag packs everything in the project folder into the web build):

```
python3 -m venv ~/.venvs/pygame_pathfinding
~/.venvs/pygame_pathfinding/bin/pip install -r requirements.txt
```

## Run on desktop

```
python main.py
```

## Controls

Left click sets the start, then the end, then paints cells. Right click resets cells. Keys 0-9 select the cell cost (0 = wall).

| Key | Action |
| --- | --- |
| `p` | Place portal entrance, then exit (at the mouse) |
| space | Start the search (steps once per press in manual mode) |
| `m` | Toggle manual stepping |
| `r` / `R` | Reset pathfinding / reset everything |
| `d` | Toggle mouse text |
| `y` | Cycle mouse text content (coords, cost/portal, heuristics) |
| `f` / `g` | Toggle search / path display |
| `t` | Toggle heuristic testing (cycles every heuristic mode) |
| `c` | Switch heuristic mode manually (`naive` is O(n!) in the number of portals, so a single step that takes longer than 3 seconds aborts the search with a log message; reset with `r`) |
| `l` | Toggle the on-screen log (off by default) |
| `h` | Toggle the help window (a small `H: help` hint is shown while it is hidden) |
| esc | Quit (desktop only, close the tab in a browser) |

### Log

Every action prints one line to the console as `[TAG] message` (tags: `SETUP`, `MODE`, `VIEW`, `UI`, `PORTAL`, `SEARCH`, `TEST`, `RESULT`, `RESET`). Press `l` to also show the most recent lines on screen for 10 seconds each, which is the only way to see them in a browser.

## Run in the browser (pygbag)

The same code runs on desktop and in the browser. `main.py` is an `async` entry point that awaits `asyncio.sleep(0)` once per frame. Browser detection lives in `platform_web.py` (`sys.platform == "emscripten"`), and the log and help overlays in `hud.py`.

Build and test locally:

```
python -m pygbag --build .     # writes build/web/ (index.html, *.apk)
python -m pygbag .             # builds and serves http://localhost:8000
```

Differences in the browser:
-- The browser console is not visible to players, so use the on-screen log (`l`) to see messages and results.
-- Esc does nothing (a page can not close its own tab).
-- Auto-stepping is time-based (200 steps per second, as on desktop) and slows down only if the browser drops below about 10 fps.
-- Stats are also shown in the browser tab title.

### Embed / publish

`python -m pygbag --archive .` writes `build/web.zip`.

-- **itch.io:** create a project of kind "HTML", upload `build/web.zip`, tick "This file will be played in the browser", and set the embed size to 800 x 600 (or larger, the canvas scales).
-- **GitHub Pages / any static host:** upload the contents of `build/web/` (it must include `index.html` and the `.apk`), then embed it in another page with:

```html
<iframe src="https://YOUR_USER.github.io/pygame_pathfinding/"
        width="800" height="600" allow="autoplay; fullscreen" style="border:0"></iframe>
```

Notes:
-- Serve over `http(s)`, opening `index.html` from `file://` does not work.
-- Browsers may require one click on the page before the game gets input/audio focus.
-- Everything in the project folder is bundled and public in the web build. Do not put secrets in it.
-- `build/` and `.venv/` are git-ignored.
