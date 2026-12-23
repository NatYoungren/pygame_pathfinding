""" Browser (pygbag / emscripten) specific behavior, isolated from the rest of the app.

    The browser console is not visible to players, so on the web build log() also
    keeps recent lines to be drawn on screen. On desktop log() is a plain print().
"""

import sys
from collections import deque
from time import monotonic

IS_WEB = sys.platform == 'emscripten'

LOG_LINES = 10      # Max number of on-screen lines
LOG_SECONDS = 10    # Seconds a line stays on screen
LOG_COLOR = (230, 230, 230)
LOG_BG_COLOR = (0, 0, 0)
LOG_ALPHA = 190

_log = deque(maxlen=LOG_LINES)


def log(msg):
    """ Print msg, and on the web also queue it for on-screen display. """
    print(msg)
    if IS_WEB:
        now = monotonic()
        for line in str(msg).strip().splitlines():
            if line.strip():
                _log.append((now, line))


def draw_log(surf, font):
    """ Draw recent log lines in the top left of surf (web only). """
    if not IS_WEB:
        return

    now = monotonic()
    lines = [line for t, line in _log if now - t < LOG_SECONDS]
    if not lines:
        return

    rendered = [font.render(line, True, LOG_COLOR) for line in lines]
    width = max(r.get_width() for r in rendered) + 10
    height = sum(r.get_height() for r in rendered) + 10

    box = surf.__class__((width, height))
    box.fill(LOG_BG_COLOR)
    box.set_alpha(LOG_ALPHA)
    surf.blit(box, (5, 5))

    y = 10
    for r in rendered:
        surf.blit(r, (10, y))
        y += r.get_height()
