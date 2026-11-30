"""Every image the app draws with Pillow: grid renders, thumbnails and the info screens."""
import math
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from config import (EFFECTS, GRID_PX, GRID_STYLES, SCREEN_H, SCREEN_W, STRIPE_GAP, STRIPE_WIDTH,
                    THUMB_W)

try:
    import qrcode
except ImportError:  # the info screens then show the text without QR codes
    qrcode = None

BACKGROUND = (33, 29, 25)  # same colours as the web page (style.scss)
TEXT = (237, 228, 211)
ACCENT = (168, 204, 156)


def save_jpeg(img, path, quality=92):
    """Saves via a temporary file, so a half-written image is never shown or cached."""
    tmp = path + ".tmp"
    img.save(tmp, "JPEG", quality=quality)
    os.replace(tmp, path)


def map_rect(image_w, image_h):
    """Where a map of this size lands on the screen: (x0, y0, w, h), fitted and centred."""
    scale = min(SCREEN_W / image_w, SCREEN_H / image_h)
    w, h = round(image_w * scale), round(image_h * scale)
    return (SCREEN_W - w) // 2, (SCREEN_H - h) // 2, w, h


# What a picture file can go wrong with: missing, not an image, damaged, absurdly large.
BAD_PICTURE = (OSError, ValueError, Image.DecompressionBombError)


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


def _split(edges, parts):
    """Points that split every span between `edges` into `parts` equal parts (not the edges)."""
    return [a + math.floor((b - a) * i / parts + 0.5) for a, b in zip(edges, edges[1:]) for i in range(1, parts)]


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
    pen = ImageDraw.Draw(layer)
    for x in _split(xs, 4):
        pen.line((x, y0, x, y0 + h - 1), fill=style["fine"]["color"], width=style["fine"]["width"])
    for y in _split(ys, 4):
        pen.line((x0, y, x0 + w - 1, y), fill=style["fine"]["color"], width=style["fine"]["width"])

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
    marks = [(x, y, style["mark"]) for x in _split(xs, 4)[0::3] + _split(xs, 4)[2::3]
             for y in _split(ys, 4)[0::3] + _split(ys, 4)[2::3]]
    corners = {(xs[0], ys[0]), (xs[0], ys[-1]), (xs[-1], ys[0]), (xs[-1], ys[-1])}
    marks += [(x, y, style["corner"] if (x, y) in corners else style["cross"]) for x in xs for y in ys]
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


LEGEND_FONT_SIZE = 24
LEGEND_PADDING = 8
LEGEND_SWATCH = 20
LEGEND_GAP = 18     # between two effects in the row
LEGEND_MARGIN = 12  # from the screen edge


def _swatch(name):
    """A small square that looks like the effect, over white so see-through colours show."""
    effect = EFFECTS[name]
    size = LEGEND_SWATCH
    swatch = Image.alpha_composite(Image.new("RGBA", (size, size), "white"),
                                   Image.new("RGBA", (size, size), effect["fill"]))
    pen = ImageDraw.Draw(swatch)
    if "stripes" in effect:
        for x in range(0, 2 * size, 8):
            pen.line([(x, 0), (x - size, size)], fill=effect["stripes"], width=2)
    pen.rectangle((0, 0, size - 1, size - 1), outline=(*TEXT, 180))  # also shows Darkness on dark maps
    return swatch


def _legend_row(names):
    """One row like "[] Fog  [] Fire" in a box, as an RGBA image."""
    text_font = font(LEGEND_FONT_SIZE)
    measure = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    labels = [EFFECTS[name]["label"] for name in names]
    w = (2 * LEGEND_PADDING + LEGEND_GAP * (len(names) - 1)
         + sum(LEGEND_SWATCH + 6 + round(measure.textlength(label, font=text_font)) for label in labels))
    h = LEGEND_FONT_SIZE + 2 * LEGEND_PADDING
    row = Image.new("RGBA", (w + 1, h + 1), (0, 0, 0, 0))
    pen = ImageDraw.Draw(row)
    pen.rounded_rectangle((0, 0, w, h), radius=6, fill=(*BACKGROUND, 225), outline=(*ACCENT, 255), width=2)
    x = LEGEND_PADDING
    for name, label in zip(names, labels):
        row.alpha_composite(_swatch(name), (x, (h - LEGEND_SWATCH) // 2))
        x += LEGEND_SWATCH + 6
        pen.text((x, LEGEND_PADDING - 1), label, font=text_font, fill=TEXT)
        x += round(measure.textlength(label, font=text_font)) + LEGEND_GAP
    return row


def draw_effect_legend(img, effects):
    """Returns `img` with a legend of the effects in use, in the middle of every
    edge, each copy facing the players on that side of the table."""
    names = [name for name in EFFECTS if any(name in names for names in effects.values())]
    if not names:
        return img
    row = _legend_row(names)
    img = img.convert("RGBA")
    W, H, m = img.width, img.height, LEGEND_MARGIN
    for angle, place in (
        (0, lambda r: ((W - r.width) // 2, H - m - r.height)),   # bottom: read from the near side
        (180, lambda r: ((W - r.width) // 2, m)),                # top: from the far side
        (-90, lambda r: (m, (H - r.height) // 2)),               # left end
        (90, lambda r: (W - m - r.width, (H - r.height) // 2)),  # right end
    ):
        turned = row.rotate(angle, expand=True)
        img.alpha_composite(turned, place(turned))
    return img.convert("RGB")


def make_thumbnail(source, out):
    with Image.open(source) as original:
        original.draft("RGB", (THUMB_W, THUMB_W))  # lets JPEG decode at a smaller size: much faster on the Pi
        img = original.convert("RGB")
    img.thumbnail((THUMB_W, THUMB_W * 2), Image.LANCZOS)
    save_jpeg(img, out, quality=85)


def font(size):
    return ImageFont.load_default(size=size)


def _qr(data, size):
    code = qrcode.QRCode(border=2, box_size=10)
    code.add_data(data)
    return code.make_image(fill_color="black", back_color="white").get_image().convert("RGB").resize(
        (size, size), Image.NEAREST)


def _centered(pen, y, text, font, fill):
    w = pen.textlength(text, font=font)
    pen.text(((SCREEN_W - w) / 2, y), text, font=font, fill=fill)


def wifi_qr_text(ssid, password):
    """The text phones read from a 'join this Wi-Fi' QR code."""
    escape = lambda s: "".join("\\" + c if c in '\\;,:"' else c for c in s)
    return f"WIFI:T:WPA;S:{escape(ssid)};P:{escape(password)};;"


def welcome_background():
    """The default look of the welcome screen, without the Wi-Fi details
    (static/screens/welcome.jpg was made from this)."""
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), BACKGROUND)
    _centered(ImageDraw.Draw(img), 90, "Map Box", font(110), ACCENT)
    return img


def welcome_screen(out, ssid, password, address, background=None):
    """Start-up screen: how to join the box's Wi-Fi and open the page, drawn on top
    of the picture `background` (or the default look if it's missing or broken)."""
    try:
        img = fit_to_screen(background)[0] if background else welcome_background()
    except BAD_PICTURE:
        img = welcome_background()

    url = f"http://{address}/"
    steps = []
    if ssid:
        wifi_text = f"Wi-Fi: {ssid}" + (f"   Password: {password}" if password else "")
        steps.append(("1. Join the Wi-Fi", wifi_text, wifi_qr_text(ssid, password) if password else None))
    steps.append((f"{len(steps) + 1}. Open Map Box", f"{address}/", url))  # the slash keeps Chrome from searching

    qr_size = 380
    column_w = SCREEN_W // len(steps)
    title_font, detail_font = font(52), font(38)
    # A dark panel behind each step keeps the text readable on any picture;
    # on the default background it's invisible.
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(layer)
    for i, (title, detail, qr_data) in enumerate(steps):
        cx = column_w * i + column_w // 2
        has_qr = bool(qrcode and qr_data)
        detail_y = 400 + qr_size + 40 if has_qr else 420
        half_w = max(pen.textlength(t, font=f) for t, f in ((title, title_font), (detail, detail_font))) / 2
        half_w = max(half_w, qr_size / 2) + 30
        pen.rounded_rectangle((cx - half_w, 270, cx + half_w, detail_y + 70), radius=16, fill=(*BACKGROUND, 215))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")

    pen = ImageDraw.Draw(img)
    for i, (title, detail, qr_data) in enumerate(steps):
        cx = column_w * i + column_w // 2
        pen.text((cx - pen.textlength(title, font=title_font) / 2, 300), title, font=title_font, fill=TEXT)
        if qrcode and qr_data:
            img.paste(_qr(qr_data, qr_size), (cx - qr_size // 2, 400))
        detail_y = 400 + qr_size + 40 if qrcode and qr_data else 420
        pen.text((cx - pen.textlength(detail, font=detail_font) / 2, detail_y), detail, font=detail_font, fill=TEXT)

    save_jpeg(img, out)


def blank_screen(out):
    """Hides the map from the players: a dim twenty-sided die and the name on a dark
    background (static/screens/blank.jpg was made from this; used if that file is broken)."""
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), BACKGROUND)
    pen = ImageDraw.Draw(img)
    dim_accent, dim_text = (66, 84, 62), (92, 84, 72)  # kept dark so it doesn't distract

    # A d20 seen from the front: a hexagon with a triangle inside, joined to its corners.
    cx, cy, r = SCREEN_W // 2, SCREEN_H // 2 - 60, 170
    hexagon = [(cx + r * math.cos(math.radians(a)), cy - r * math.sin(math.radians(a)))
               for a in (90, 150, 210, 270, 330, 30)]  # top, upper-left, lower-left, bottom, ...
    top, upper_left, lower_left, bottom, lower_right, upper_right = hexagon
    tri_top = (cx, cy - r * 0.55)
    tri_left = (cx - r * 0.5, cy + r * 0.3)
    tri_right = (cx + r * 0.5, cy + r * 0.3)
    lines = [hexagon + [top], [tri_top, tri_left, tri_right, tri_top],
             [tri_top, top], [tri_top, upper_left], [tri_top, upper_right],
             [tri_left, upper_left], [tri_left, lower_left], [tri_left, bottom],
             [tri_right, upper_right], [tri_right, lower_right], [tri_right, bottom]]
    for line in lines:
        pen.line(line, fill=dim_accent, width=5, joint="curve")

    _centered(pen, cy + r + 50, "Map Box", font(60), dim_text)
    save_jpeg(img, out)


def message_screen(out, title, detail=""):
    """A full-screen message, for example while the box shuts down."""
    img = Image.new("RGB", (SCREEN_W, SCREEN_H), BACKGROUND)
    pen = ImageDraw.Draw(img)
    _centered(pen, SCREEN_H // 2 - 110, title, font(90), ACCENT)
    if detail:
        _centered(pen, SCREEN_H // 2 + 30, detail, font(46), TEXT)
    save_jpeg(img, out)
