"""Effects painted on a map's grid squares, like fog or fire.

A map's effects are stored with it in the library as {"col,row": [names]}:
column and row count from the map's top-left corner, the same squares the grid
draws. A square has one or two effects, the older one first.
"""
import math

from PIL import Image

import library
from config import EFFECTS, GRID_PX, MAX_EFFECTS_PER_SQUARE
from images import map_rect


def rect_of(entry):
    """Where the map sits on the screen: (x0, y0, w, h)."""
    with Image.open(library.image_path(entry)) as img:  # reads only the size
        return map_rect(img.width, img.height)


def grid_size(rect):
    """(columns, rows) of squares, counting partly visible ones at the edges."""
    return math.ceil(rect[2] / GRID_PX), math.ceil(rect[3] / GRID_PX)


def clean(raw, rect):
    """Checks effects sent by the page. Raises ValueError if they can't be saved."""
    if not isinstance(raw, dict):
        raise ValueError("No effects sent")
    cols, rows = grid_size(rect)
    cleaned = {}
    for key, names in raw.items():
        try:
            col, row = (int(n) for n in str(key).split(","))
        except ValueError:
            raise ValueError("Unknown square")
        if not (0 <= col < cols and 0 <= row < rows):
            raise ValueError("A square is outside the map")
        if not isinstance(names, list) or len(names) > MAX_EFFECTS_PER_SQUARE:
            raise ValueError(f"A square can have at most {MAX_EFFECTS_PER_SQUARE} effects")
        if any(name not in EFFECTS for name in names) or len(set(names)) != len(names):
            raise ValueError("Unknown effect")
        if names:
            cleaned[f"{col},{row}"] = names
    return cleaned
