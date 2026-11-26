"""Lines the DM draws on a map in the Effects tab's Draw mode.

A map's drawing is stored with it in the library as a list of strokes:
  {"mode": "draw" | "erase", "color": "#rrggbb", "size": px, "points": [[x, y], ...]}
in screen pixels. An erase stroke rubs out the drawing (never the map) where it goes.
"""
import re

from config import SCREEN_H, SCREEN_W

MAX_STROKES = 500
MAX_POINTS = 2000          # per stroke
MAX_TOTAL_POINTS = 60000   # keeps saving and the Pi quick
SIZES = range(2, 61)       # brush sizes in screen pixels
COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")


def clean(raw):
    """Checks strokes sent by the page. Raises ValueError if they can't be saved."""
    if not isinstance(raw, list):
        raise ValueError("No drawing sent")
    if len(raw) > MAX_STROKES:
        raise ValueError(f"A drawing can have at most {MAX_STROKES} lines. Clear some first.")
    strokes, total = [], 0
    for s in raw:
        if not isinstance(s, dict):
            raise ValueError("Unknown line in the drawing")
        mode, color, size, points = s.get("mode"), s.get("color"), s.get("size"), s.get("points")
        if mode not in ("draw", "erase") or not isinstance(color, str) or not COLOR.match(color):
            raise ValueError("Unknown line in the drawing")
        if size not in SIZES or not isinstance(points, list) or not 1 <= len(points) <= MAX_POINTS:
            raise ValueError("Unknown line in the drawing")
        try:
            points = [[min(max(int(x), 0), SCREEN_W - 1), min(max(int(y), 0), SCREEN_H - 1)] for x, y in points]
        except (TypeError, ValueError):
            raise ValueError("Unknown line in the drawing")
        total += len(points)
        strokes.append({"mode": mode, "color": color.lower(), "size": size, "points": points})
    if total > MAX_TOTAL_POINTS:
        raise ValueError("This drawing is too detailed to save. Clear some lines first.")
    return strokes
