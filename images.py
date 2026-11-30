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


# ---------- the Sheikah Slate look, as on the web page (static/style/_variables.scss) ----------

SLATE_BG = (10, 22, 40)         # $bg
SLATE_FRAME = (63, 182, 232)    # $cyan-dim
SLATE_CYAN = (95, 210, 255)     # $cyan
SLATE_TEXT = (205, 238, 255)    # $text
SLATE_GLOW = ((10, 141, 215), (79, 192, 255))  # $text-glow
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def slate_font(kind, size):
    """"title" (Hylia) or "text" (Roboto italic), the page's own fonts (.woff works with
    every FreeType); Pillow's own font if a file can't be read."""
    file = {"title": "hyliaserifbeta-regular-webfont.woff", "text": "roboto-latin-400-italic.woff"}[kind]
    try:
        return ImageFont.truetype(os.path.join(STATIC_DIR, "font", file), size)
    except OSError:
        return font(size)


def glowing_text(img, lines, blur=1.0):
    """Draws (x, y, text, font, colour) lines on the RGBA image `img` with the slate's
    blue glow under them. `blur` scales the glow, for bigger text."""
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(glow)
    for x, y, text, text_font, _ in lines:
        pen.text((x, y), text, font=text_font, fill=(255, 255, 255, 255))
    alpha = glow.getchannel("A")
    for colour, radius, strength, dy in ((SLATE_GLOW[0], 6, 0.9, 1), (SLATE_GLOW[1], 4, 0.8, 0)):
        a = alpha.filter(ImageFilter.GaussianBlur(radius * blur)).point(lambda v: round(v * strength))
        layer = Image.new("RGBA", img.size, (*colour, 0))
        layer.putalpha(a)
        img.alpha_composite(layer, (0, round(dy * blur)))
    pen = ImageDraw.Draw(img)
    for x, y, text, text_font, colour in lines:
        pen.text((x, y), text, font=text_font, fill=colour)


def slate_panel(pen, box, opacity=225, out=4, arm=14, width=2):
    """A navy panel with a thin cyan frame and brighter corner brackets sticking out
    `out` pixels, like a selected entry in the compendium."""
    x0, y0, x1, y1 = box
    pen.rectangle(box, fill=(*SLATE_BG, opacity), outline=(*SLATE_FRAME, 200), width=1)
    for cx, cy, dx, dy in ((x0 - out, y0 - out, 1, 1), (x1 + out, y0 - out, -1, 1),
                           (x0 - out, y1 + out, 1, -1), (x1 + out, y1 + out, -1, -1)):
        pen.line((cx, cy, cx + dx * arm, cy), fill=SLATE_CYAN, width=width)
        pen.line((cx, cy, cx, cy + dy * arm), fill=SLATE_CYAN, width=width)


# Height of the frame pictures in static/images, and the right corner's lead-in over the strip.
FRAME_PICTURE_H = {"top": 323, "bottom": 179}
FRAME_LEAD = 60


def _frame_strip(which, width, height):
    """The stone frame along the top or bottom (static/images/frame-*.png, as the page
    draws it): the corners at their own shape, the rune strip repeated between them
    and the glow spread across. RGBA, `width` x `height`."""
    def piece(part):
        with Image.open(os.path.join(STATIC_DIR, "images", f"frame-{which}-{part}.png")) as p:
            p = p.convert("RGBA")
        return p.resize((max(1, round(p.width * height / p.height)), height), Image.LANCZOS)

    left, right, strip = piece("left"), piece("right"), piece("strip")
    lead = round(FRAME_LEAD * height / FRAME_PICTURE_H[which])
    start, end = left.width, width - right.width + lead
    out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    with Image.open(os.path.join(STATIC_DIR, "images", f"frame-{which}-glow.png")) as g:
        out.alpha_composite(g.convert("RGBA").resize((end - start, height), Image.BILINEAR), (start, 0))
    band = Image.new("RGBA", (end - start, height), (0, 0, 0, 0))
    for x in range(0, end - start, strip.width):
        band.alpha_composite(strip, (x, 0))
    out.alpha_composite(band, (start, 0))
    out.alpha_composite(left, (0, 0))
    out.alpha_composite(right, (width - right.width, 0))
    return out


def slate_background():
    """A navy slate with a soft light from the top and the stone frame at the top and
    bottom, like the web page. RGBA, screen sized."""
    img = Image.new("RGBA", (SCREEN_W, SCREEN_H), (*SLATE_BG, 255))
    small_w, small_h = SCREEN_W // 8, SCREEN_H // 8
    light = Image.new("L", (small_w, small_h), 0)
    ImageDraw.Draw(light).ellipse((-small_w // 4, -small_h, small_w + small_w // 4, small_h * 0.7), fill=45)
    light = light.filter(ImageFilter.GaussianBlur(18)).resize((SCREEN_W, SCREEN_H), Image.BILINEAR)
    glow = Image.new("RGBA", (SCREEN_W, SCREEN_H), (*SLATE_FRAME, 0))
    glow.putalpha(light)
    img.alpha_composite(glow)
    try:
        img.alpha_composite(_frame_strip("top", SCREEN_W, 200), (0, 0))
        img.alpha_composite(_frame_strip("bottom", SCREEN_W, 120), (0, SCREEN_H - 120))
    except OSError:
        pass  # the frame pictures are missing: just the slate
    return img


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
    (static/screens/welcome.jpg was made from this): the slate with its stone frame
    and the name glowing in Hylia capitals."""
    img = slate_background()
    title_font = slate_font("title", 110)
    title = "MAP BOX"
    w = ImageDraw.Draw(img).textlength(title, font=title_font)
    glowing_text(img, [((SCREEN_W - w) / 2, 110, title, title_font, (217, 246, 255))], blur=2)
    return img.convert("RGB")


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
        wifi_lines = [f"Wi-Fi: {ssid}"] + ([f"Password: {password}"] if password else [])
        steps.append(("1. Join the Wi-Fi", wifi_lines, wifi_qr_text(ssid, password) if password else None))
    steps.append((f"{len(steps) + 1}. Open Map Box", [f"{address}/"], url))  # the slash keeps Chrome from searching

    qr_size = 380
    line_h = 48
    column_w = SCREEN_W // len(steps)
    title_font, detail_font = slate_font("title", 50), slate_font("text", 38)
    # Each step on a slate panel, like a compendium entry; it also keeps the text
    # readable on any picture. All panels are as wide and as tall as the biggest one.
    img = img.convert("RGBA")
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(layer)
    steps = [(title.upper(), lines, qr_data if qrcode else None) for title, lines, qr_data in steps]
    half_w = max(max(pen.textlength(title, font=title_font),
                     *(pen.textlength(line, font=detail_font) for line in lines)) / 2
                 for title, lines, _ in steps)
    half_w = max(half_w, qr_size / 2) + 30
    detail_y = 400 + qr_size + 40 if any(qr for _, _, qr in steps) else 420
    bottom = detail_y + max(len(lines) for _, lines, _ in steps) * line_h + 22
    texts, codes = [], []
    for i, (title, lines, qr_data) in enumerate(steps):
        cx = column_w * i + column_w // 2
        slate_panel(pen, (cx - half_w, 270, cx + half_w, bottom), opacity=215, out=6, arm=22, width=3)
        if qr_data:  # a thin cyan frame around the code
            q = qr_size // 2
            pen.rectangle((cx - q - 4, 396, cx + q + 3, 400 + qr_size + 3), outline=(*SLATE_CYAN, 255), width=2)
            codes.append((_qr(qr_data, qr_size), (cx - q, 400)))
        texts.append((cx - pen.textlength(title, font=title_font) / 2, 300, title, title_font, SLATE_CYAN))
        for n, line in enumerate(lines):
            texts.append((cx - pen.textlength(line, font=detail_font) / 2, detail_y + n * line_h, line,
                          detail_font, SLATE_TEXT))
    img.alpha_composite(layer)
    for code, place in codes:
        img.paste(code, place)
    glowing_text(img, texts, blur=1.5)

    save_jpeg(img.convert("RGB"), out)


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
