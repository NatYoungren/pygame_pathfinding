""" On-screen log and help overlay.

    log() always prints to the console, and records the line for the on-screen log.
    Every line has the form '[TAG] message'.
"""

from collections import deque
from time import monotonic

import pygame as pg

from platform_web import IS_WEB

# Log vars
LOG_LINES = 10          # Max number of lines kept on screen
LOG_SECONDS = 10        # Seconds a line stays on screen

# Style vars
PANEL_COLOR = (0, 0, 0)
PANEL_ALPHA = 190
TEXT_COLOR = (230, 230, 230)
KEY_COLOR = (150, 200, 255)
PAD = 6                 # Padding inside panels, and distance from screen edges

HELP_HINT = 'H: help'
HELP_ROWS = [('Click', 'Set start, end, then paint'),
             ('R-click', 'Reset cell'),
             ('0-9', 'Cell cost (0 = wall)'),
             ('P', 'Portal entrance / exit'),
             ('Space', 'Start / step'),
             ('M', 'Manual stepping'),
             ('R / Shift+R', 'Reset / reset all'),
             ('F / G', 'Search / path display'),
             ('D / Y', 'Mouse text / content'),
             ('T', 'Heuristic testing'),
             ('C', 'Heuristic mode'),
             ('L', 'Log'),
             ('H', 'Help')]
if not IS_WEB:
    HELP_ROWS.append(('Esc', 'Quit'))

_log = deque(maxlen=LOG_LINES)


def log(tag, msg):
    """ Print '[TAG] msg' to the console and record it for the on-screen log. """
    line = f'[{tag}] {msg}'
    print(line)
    _log.append((monotonic(), line))


def fmt_pos(pos):
    """ Format a cell coordinate as '(x, y)' using plain ints. """
    return f'({int(pos[0])}, {int(pos[1])})'


def _panel(size):
    panel = pg.Surface(size)
    panel.fill(PANEL_COLOR)
    panel.set_alpha(PANEL_ALPHA)
    return panel


def draw_log(surf, font):
    """ Draw recent log lines in the top left of surf. """
    now = monotonic()
    rendered = [font.render(line, True, TEXT_COLOR) for t, line in _log if now - t < LOG_SECONDS]
    if not rendered:
        return

    width = max(r.get_width() for r in rendered) + PAD * 2
    height = sum(r.get_height() for r in rendered) + PAD * 2
    surf.blit(_panel((width, height)), (PAD, PAD))

    y = PAD * 2
    for r in rendered:
        surf.blit(r, (PAD * 2, y))
        y += r.get_height()


def draw_help(surf, font, expanded):
    """ Draw the help window (top right) if expanded, otherwise a one line hint (bottom left). """
    if not expanded:
        hint = font.render(HELP_HINT, True, TEXT_COLOR)
        w, h = hint.get_size()
        pos = (PAD, surf.get_height() - h - PAD * 3)
        surf.blit(_panel((w + PAD * 2, h + PAD * 2)), pos)
        surf.blit(hint, (pos[0] + PAD, pos[1] + PAD))
        return

    keys = [font.render(k, True, KEY_COLOR) for k, _ in HELP_ROWS]
    descs = [font.render(d, True, TEXT_COLOR) for _, d in HELP_ROWS]
    key_w = max(k.get_width() for k in keys) + PAD * 2
    width = key_w + max(d.get_width() for d in descs) + PAD * 2
    row_h = keys[0].get_height()
    height = row_h * len(keys) + PAD * 2

    x = surf.get_width() - width - PAD
    surf.blit(_panel((width, height)), (x, PAD))
    for i, (k, d) in enumerate(zip(keys, descs)):
        y = PAD * 2 + row_h * i
        surf.blit(k, (x + PAD, y))
        surf.blit(d, (x + PAD + key_w, y))
