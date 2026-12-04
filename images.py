"""Map images drawn with Pillow: maps fitted to the screen, grids, effects, drawings
and thumbnails. The Sheikah Slate's own screens are in slate_screens.py."""
import math
import os
import tempfile

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from config import (EFFECTS, GRID_PX, GRID_STYLES, MAX_IMAGE_SIDE, SCREEN_H, SCREEN_W,
                    STRIPE_GAP, STRIPE_WIDTH, THUMB_W)


def save_jpeg(img, path, quality=92):
    """Saves via a temporary file of its own, so a half-written image is never shown
    or cached, even when two threads save the same image at once."""
    fd, tmp = tempfile.mkstemp(suffix=".tmp", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "wb") as out:
            img.save(out, "JPEG", quality=quality)
        os.replace(tmp, path)
    except BaseException:
        os.remove(tmp)
        raise


def check_image(source):
    """Checks that `source` (a path or file object) is a JPEG or PNG no wider or taller
    than MAX_IMAGE_SIDE. Returns ".jpg" or ".png"; raises ValueError otherwise."""
    try:
        with Image.open(source) as img:
            fmt, size = img.format, img.size
            img.verify()
    except Exception:
        raise ValueError("Not a JPEG or PNG image")
    if fmt not in ("JPEG", "PNG"):
        raise ValueError("Not a JPEG or PNG image")
    if max(size) > MAX_IMAGE_SIDE:
        raise ValueError(f"The image is too big (at most {MAX_IMAGE_SIDE} pixels on a side)")
    return ".png" if fmt == "PNG" else ".jpg"


def map_rect(image_w, image_h):
    """Where a map of this size lands on the screen: (x0, y0, w, h), fitted and centred."""
    scale = min(SCREEN_W / image_w, SCREEN_H / image_h)
    w, h = round(image_w * scale), round(image_h * scale)
    return (SCREEN_W - w) // 2, (SCREEN_H - h) // 2, w, h


def fit_to_screen(source):
    """The picture fitted and centred on a screen-sized black canvas: (image, rect)."""
    with Image.open(source) as original:
        img = original.convert("RGB")
    x0, y0, w, h = map_rect(img.width, img.height)
    canvas = Image.new("RGB", (SCREEN_W, SCREEN_H), "black")
    canvas.paste(img.resize((w, h), Image.LANCZOS), (x0, y0))
    return canvas, (x0, y0, w, h)


def render_for_screen(source, out, grid):
    """Fits the map on a screen-sized black canvas and draws the grid over the map.
    `grid` is a key of GRID_STYLES, or "none" for no grid."""
    canvas, rect = fit_to_screen(source)
    save_jpeg(draw_grid(canvas, rect, grid), out)


def grid_lines(rect):
    """Where the grid lines go on the map `rect`: (xs, ys), from its left/top edge
    to its right/bottom edge. The squares fill the map exactly, as close to
    GRID_PX (1 inch) as possible, so there's never a narrow last row or column.
    Square (col, row) spans xs[col]..xs[col + 1] and ys[row]..ys[row + 1].
    static/js/screen-preview.js gridLines does the same for the page."""
    x0, y0, w, h = rect
    cols = max(1, math.floor(w / GRID_PX + 0.5))
    rows = max(1, math.floor(h / GRID_PX + 0.5))
    # floor(v + 0.5) rounds like JavaScript's Math.round, so both draw the same pixels.
    xs = [x0 + math.floor(i * w / cols + 0.5) for i in range(cols + 1)]
    ys = [y0 + math.floor(i * h / rows + 0.5) for i in range(rows + 1)]
    return xs, ys


def draw_grid(img, rect, grid):
    """Returns `img` with the grid lines over the map area `rect`."""
    if grid not in GRID_STYLES:
        return img
    if GRID_STYLES[grid].get("kind") == "sheikah":
        return draw_sheikah_grid(img, rect, GRID_STYLES[grid])
    x0, y0, w, h = rect
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(layer)
    # The lines inside the map...
    xs, ys = grid_lines(rect)
    lines = [[(x, y0), (x, y0 + h - 1)] for x in xs[1:-1]]
    lines += [[(x0, y), (x0 + w - 1, y)] for y in ys[1:-1]]
    # ...and a frame drawn inward along its edge, so the outer lines are never
    # cut off by the screen: the line on the outer pixels, a thin edge inside it.
    style = GRID_STYLES[grid]
    frame = (x0, y0, x0 + w - 1, y0 + h - 1)
    frame_widths = ((style["edge"]["width"] + style["line"]["width"]) // 2, style["line"]["width"])
    for part, frame_width in zip((style["edge"], style["line"]), frame_widths):
        for line in lines:
            pen.line(line, fill=part["color"], width=part["width"])
        pen.rectangle(frame, outline=part["color"], width=frame_width)
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def _cross(pen, x, y, arm, width, color):
    pen.line((x - arm, y, x + arm, y), fill=color, width=width)
    pen.line((x, y - arm, x, y + arm), fill=color, width=width)


def draw_sheikah_grid(img, rect, style):
    """The Sheikah Slate grid (see GRID_STYLES["sheikah"]). Same as drawSheikahGrid in
    static/js/screen-preview.js."""
    x0, y0, w, h = rect
    xs, ys = grid_lines(rect)
    # the frame lines sit on the map's outer pixels, so they're never cut off
    lw = style["line"]["width"]
    xs = [x0 + lw // 2, *xs[1:-1], x0 + w - 1 - lw // 2]
    ys = [y0 + lw // 2, *ys[1:-1], y0 + h - 1 - lw // 2]
    main = [(x, y0, x, y0 + h - 1) for x in xs] + [(x0, y, x0 + w - 1, y) for y in ys]

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    glow_pen = ImageDraw.Draw(glow)
    for line in main:
        glow_pen.line(line, fill=style["glow"]["color"], width=style["glow"]["width"])
    layer = Image.alpha_composite(layer, glow.filter(ImageFilter.GaussianBlur(style["glow"]["blur"])))
    pen = ImageDraw.Draw(layer)
    for line in main:
        pen.line(line, fill=style["line"]["color"], width=lw)

    # crosses: a light edge first, then the cross itself
    edge = style["mark_edge"]
    corners = {(xs[0], ys[0]), (xs[0], ys[-1]), (xs[-1], ys[0]), (xs[-1], ys[-1])}
    marks = [(x, y, style["corner"] if (x, y) in corners else style["cross"]) for x in xs for y in ys]
    for x, y, part in marks:
        _cross(pen, x, y, part["arm"] + 1, part["width"] + edge["width"], edge["color"])
    for x, y, part in marks:
        _cross(pen, x, y, part["arm"], part["width"], part["color"])

    # nothing outside the map (the corner crosses and the glow stick out)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rectangle((x0, y0, x0 + w - 1, y0 + h - 1), fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def effect_shapes(rect, effects):
    """{effect name: [polygons]} for the squares in `effects` ({"col,row": [names]}).
    One effect fills its square; with two, the older one gets the top-left half."""
    xs, ys = grid_lines(rect)
    shapes = {}
    for key, names in effects.items():
        col, row = map(int, key.split(","))
        left, right, top, bottom = xs[col], xs[col + 1], ys[row], ys[row + 1]
        if len(names) == 1:
            parts = [[(left, top), (right, top), (right, bottom), (left, bottom)]]
        else:
            parts = [[(left, top), (right, top), (left, bottom)],
                     [(right, top), (right, bottom), (left, bottom)]]
        for name, polygon in zip(names, parts):
            shapes.setdefault(name, []).append(polygon)
    return shapes


def draw_effects(img, rect, effects):
    """Returns `img` with the effects painted on their squares, cut off at the map's edge."""
    x0, y0, w, h = rect
    img = img.convert("RGBA")
    clear = Image.new("RGBA", img.size, (0, 0, 0, 0))
    inside_map = Image.new("L", img.size, 0)
    ImageDraw.Draw(inside_map).rectangle((x0, y0, x0 + w - 1, y0 + h - 1), fill=255)

    for name, polygons in effect_shapes(rect, effects).items():
        effect = EFFECTS[name]
        mask = Image.new("L", img.size, 0)
        pen = ImageDraw.Draw(mask)
        for polygon in polygons:
            pen.polygon(polygon, fill=255)
        mask = ImageChops.multiply(mask, inside_map)

        paint = Image.new("RGBA", img.size, effect["fill"])
        if "stripes" in effect:
            stripes = ImageDraw.Draw(paint)
            for x in range(0, img.width + img.height, STRIPE_GAP):
                stripes.line([(x, 0), (x - img.height, img.height)],
                             fill=effect["stripes"], width=STRIPE_WIDTH)
        img = Image.alpha_composite(img, Image.composite(paint, clear, mask))
    return img.convert("RGB")


def draw_strokes(img, strokes):
    """Returns `img` with the DM's drawing on top (see drawing.py). The lines are
    drawn on their own layer first, so an erase stroke only rubs out lines."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(layer)
    for stroke in strokes:
        size = stroke["size"]
        color = (0, 0, 0, 0) if stroke["mode"] == "erase" else stroke["color"]
        points = [tuple(p) for p in stroke["points"]]
        if len(points) > 1:
            pen.line(points, fill=color, width=size, joint="curve")
        r = size / 2
        for x, y in (points[0], points[-1]):  # round ends, as on the page
            pen.ellipse((x - r, y - r, x + r, y + r), fill=color)
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def make_thumbnail(source, out):
    with Image.open(source) as original:
        original.draft("RGB", (THUMB_W, THUMB_W))  # lets JPEG decode at a smaller size: much faster on the Pi
        img = original.convert("RGB")
    img.thumbnail((THUMB_W, THUMB_W * 2), Image.LANCZOS)
    save_jpeg(img, out, quality=85)
