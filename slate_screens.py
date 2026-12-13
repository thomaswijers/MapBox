"""The Sheikah Slate look drawn with Pillow, as on the web page (static/style/_variables.scss):
glowing text on navy panels, the effects legend, the Sheikah QR codes and the
Slate's own screens (welcome and shutting down)."""
import math
import os

import qrcode
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import BLANK_PICTURE, EFFECTS, SCREEN_H, SCREEN_W, WELCOME_PICTURE
from images import fit_to_screen, save_jpeg

SLATE_BG = (10, 22, 40)         # $bg
SLATE_FRAME = (63, 182, 232)    # $cyan-dim
SLATE_CYAN = (95, 210, 255)     # $cyan
SLATE_TEXT = (205, 238, 255)    # $text
SLATE_GLOW = ((10, 141, 215), (79, 192, 255))  # $text-glow
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def slate_font(kind, size):
    """"title" (Hylia) or "text" (Roboto italic), the page's own fonts (.woff works with
    every FreeType)."""
    file = {"title": "hyliaserifbeta-regular-webfont.woff", "text": "roboto-latin-400-italic.woff"}[kind]
    return ImageFont.truetype(os.path.join(STATIC_DIR, "font", file), size)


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


def place_on_edges(img, box, margin, edges):
    """Draws the RGBA image `box` on `img` (RGBA) in the middle of each of `edges`, `margin`
    pixels from it, every copy turned to face the players on that side of the table."""
    W, H = img.size
    for edge in edges:
        turned = box.rotate({"bottom": 0, "top": 180, "left": -90, "right": 90}[edge], expand=True)
        w, h = turned.size
        img.alpha_composite(turned, {"bottom": ((W - w) // 2, H - margin - h), "top": ((W - w) // 2, margin),
                                     "left": (margin, (H - h) // 2), "right": (W - margin - w, (H - h) // 2)}[edge])


# ---------- the effects legend ----------

LEGEND_FONT_SIZE = 24
LEGEND_PADDING = 8
LEGEND_SWATCH = 20
LEGEND_GAP = 18     # between two effects in the row
LEGEND_MARGIN = 12  # from the screen edge to the panel
LEGEND_GLOW = 12    # room around the panel for its corner brackets and glow
LEGEND_DEPTH = LEGEND_MARGIN + LEGEND_FONT_SIZE + 2 * LEGEND_PADDING  # from the screen edge to its inner side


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
    pen.rectangle((0, 0, size - 1, size - 1), outline=(*SLATE_TEXT, 200))  # also shows Darkness on dark maps
    return swatch


def _legend_row(names):
    """One row like "[] Fog  [] Fire" on a slate panel, as an RGBA image with LEGEND_GLOW
    pixels of room on every side for the corner brackets and the glow."""
    text_font = slate_font("text", LEGEND_FONT_SIZE)
    measure = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    labels = [EFFECTS[name]["label"] for name in names]
    w = (2 * LEGEND_PADDING + LEGEND_GAP * (len(names) - 1)
         + sum(LEGEND_SWATCH + 8 + round(measure.textlength(label, font=text_font)) for label in labels))
    h = LEGEND_FONT_SIZE + 2 * LEGEND_PADDING
    g = LEGEND_GLOW
    row = Image.new("RGBA", (w + 2 * g, h + 2 * g), (0, 0, 0, 0))
    slate_panel(ImageDraw.Draw(row), (g, g, g + w, g + h))
    x, texts = g + LEGEND_PADDING, []
    for name, label in zip(names, labels):
        row.alpha_composite(_swatch(name), (x, g + (h - LEGEND_SWATCH) // 2))
        x += LEGEND_SWATCH + 8
        texts.append((x, g + LEGEND_PADDING - 2, label, text_font, SLATE_TEXT))
        x += round(measure.textlength(label, font=text_font)) + LEGEND_GAP
    glowing_text(row, texts)
    return row


def legend_names(effects):
    """The effects used on a map, in the legend's order. Without any, there is no legend."""
    return [name for name in EFFECTS if any(name in names for names in effects.values())]


def draw_effect_legend(img, effects):
    """Returns `img` with a legend of the effects in use, in the middle of every
    edge, each copy facing the players on that side of the table."""
    names = legend_names(effects)
    if not names:
        return img
    img = img.convert("RGBA")
    place_on_edges(img, _legend_row(names), LEGEND_MARGIN - LEGEND_GLOW, ("bottom", "top", "left", "right"))
    return img.convert("RGB")


# ---------- QR codes ----------

# The QR codes look carved, like the runes. Dark on light with a wide light border, and
# the three corner squares kept, so phones still read them.
QR_DARK, QR_LIGHT, QR_ACCENT = (8, 24, 58), (206, 240, 255), (10, 92, 150)
QR_FILL = 0.8  # how much of the square the code itself takes; the rest is a light border
QR_FINE = 3    # drawn this much bigger, then made smaller, for smooth edges
QR_RUNE = "M"  # the rune in the middle


def _cut_square(x, y, side, cut):
    """The corners of a square with cut corners."""
    x1, y1 = x + side, y + side
    return [(x + cut, y), (x1 - cut, y), (x1, y + cut), (x1, y1 - cut),
            (x1 - cut, y1), (x + cut, y1), (x, y1 - cut), (x, y + cut)]


def _qr(data, size):
    """A Sheikah-styled QR code, `size` pixels square. The strongest error correction
    makes up for the blocks left out around the rune in the middle."""
    code = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_H)
    code.add_data(data)
    code.make(fit=True)
    matrix = code.get_matrix()
    n = len(matrix)
    # every code is as big as the others, however many blocks it has
    code_size = round(size * QR_FILL)
    unit = math.ceil(code_size / n) * QR_FINE
    side = n * unit
    hole = max(5, n // 5) | 1
    hole_start = (n - hole) // 2
    corners = ((0, 0), (0, n - 7), (n - 7, 0))

    def dark(row, col):
        """Is this one of the blocks drawn one by one?"""
        if not (0 <= row < n and 0 <= col < n and matrix[row][col]):
            return False
        if any(r <= row < r + 7 and c <= col < c + 7 for r, c in corners):
            return False
        return not all(hole_start <= v < hole_start + hole for v in (row, col))

    img = Image.new("RGB", (side, side), QR_LIGHT)
    pen = ImageDraw.Draw(img)
    cut = unit * 0.34
    for row in range(n):
        for col in range(n):
            if not dark(row, col):
                continue
            x, y = col * unit, row * unit
            x1, y1 = x + unit, y + unit
            up, down = dark(row - 1, col), dark(row + 1, col)
            left, right = dark(row, col - 1), dark(row, col + 1)
            # neighbours join into one stroke; only its free corners are cut
            pen.polygon(([(x, y)] if up or left else [(x, y + cut), (x + cut, y)])
                        + ([(x1, y)] if up or right else [(x1 - cut, y), (x1, y + cut)])
                        + ([(x1, y1)] if down or right else [(x1, y1 - cut), (x1 - cut, y1)])
                        + ([(x, y1)] if down or left else [(x + cut, y1), (x, y1 - cut)]), fill=QR_DARK)
    for row, col in corners:
        x, y = col * unit, row * unit
        pen.polygon(_cut_square(x, y, 7 * unit, 1.3 * unit), fill=QR_DARK)
        pen.polygon(_cut_square(x + unit, y + unit, 5 * unit, 0.9 * unit), fill=QR_LIGHT)
        pen.polygon(_cut_square(x + 2 * unit, y + 2 * unit, 3 * unit, 0.75 * unit), fill=QR_ACCENT)
    rune = ImageFont.truetype(os.path.join(STATIC_DIR, "font", "sheikah-complete.ttf"), int(hole * unit * 0.72))
    x0, y0, x1, y1 = pen.textbbox((0, 0), QR_RUNE, font=rune)
    pen.text(((side - x0 - x1) / 2, (side - y0 - y1) / 2), QR_RUNE, font=rune, fill=QR_ACCENT)
    out = Image.new("RGB", (size, size), QR_LIGHT)
    out.paste(img.resize((code_size, code_size), Image.LANCZOS), ((size - code_size) // 2, (size - code_size) // 2))
    return out


def wifi_qr_text(ssid, password):
    """The text phones read from a 'join this Wi-Fi' QR code."""
    escape = lambda s: "".join("\\" + c if c in '\\;,:"' else c for c in s)
    return f"WIFI:T:WPA;S:{escape(ssid)};P:{escape(password)};;"



# ---------- the Slate's own screens ----------

def welcome_screen(out, ssid, password, address):
    """Start-up screen: how to join the Sheikah Slate's Wi-Fi and open the page, drawn on
    top of static/screens/welcome.jpg."""
    img = fit_to_screen(WELCOME_PICTURE)[0]

    url = f"http://{address}/"
    steps = []
    if ssid:
        wifi_lines = [f"Wi-Fi: {ssid}"] + ([f"Password: {password}"] if password else [])
        steps.append(("1. Join the Wi-Fi", wifi_lines, wifi_qr_text(ssid, password) if password else None))
    steps.append((f"{len(steps) + 1}. Open Sheikah Map Tool", [f"{address}/"], url))  # the slash keeps Chrome from searching

    qr_size = 300
    line_h = 44
    top = 350  # under the title in static/screens/welcome.jpg
    qr_y = top + 110
    column_w = SCREEN_W // len(steps)
    title_font, detail_font = slate_font("title", 44), slate_font("text", 34)
    # Each step on a slate panel, like a compendium entry; it also keeps the text
    # readable on any picture. All panels are as wide and as tall as the biggest one.
    img = img.convert("RGBA")
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(layer)
    steps = [(title.upper(), lines, qr_data) for title, lines, qr_data in steps]
    half_w = max(max(pen.textlength(title, font=title_font),
                     *(pen.textlength(line, font=detail_font) for line in lines)) / 2
                 for title, lines, _ in steps)
    half_w = max(half_w, qr_size / 2) + 30
    detail_y = qr_y + (qr_size + 30 if any(qr for _, _, qr in steps) else 0)
    bottom = detail_y + max(len(lines) for _, lines, _ in steps) * line_h + 22
    texts, codes = [], []
    for i, (title, lines, qr_data) in enumerate(steps):
        cx = column_w * i + column_w // 2
        slate_panel(pen, (cx - half_w, top, cx + half_w, bottom), opacity=215, out=6, arm=22, width=3)
        if qr_data:  # a thin cyan frame around the code
            q = qr_size // 2
            pen.rectangle((cx - q - 4, qr_y - 4, cx + q + 3, qr_y + qr_size + 3), outline=(*SLATE_CYAN, 255), width=2)
            codes.append((_qr(qr_data, qr_size), (cx - q, qr_y)))
        texts.append((cx - pen.textlength(title, font=title_font) / 2, top + 28, title, title_font, SLATE_CYAN))
        for n, line in enumerate(lines):
            texts.append((cx - pen.textlength(line, font=detail_font) / 2, detail_y + n * line_h, line,
                          detail_font, SLATE_TEXT))
    img.alpha_composite(layer)
    for code, place in codes:
        img.paste(code, place)
    glowing_text(img, texts, blur=1.5)

    save_jpeg(img.convert("RGB"), out)


def message_screen(out, title, detail=""):
    """A full-screen message on static/screens/blank.jpg, for example while the Sheikah
    Slate shuts down: the title in glowing Hylia capitals over the detail, on a panel."""
    img = fit_to_screen(BLANK_PICTURE)[0].convert("RGBA")
    title_font, detail_font = slate_font("title", 80), slate_font("text", 40)
    title = title.upper()
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(layer)
    half_w = max(pen.textlength(title, font=title_font), pen.textlength(detail, font=detail_font)) / 2 + 50
    cx, top, bottom = SCREEN_W / 2, SCREEN_H / 2 - 120, SCREEN_H / 2 + (110 if detail else 0)
    slate_panel(pen, (cx - half_w, top, cx + half_w, bottom), opacity=215, out=6, arm=22, width=3)
    img.alpha_composite(layer)
    texts = [(cx - pen.textlength(title, font=title_font) / 2, top + 40, title, title_font, SLATE_CYAN)]
    if detail:
        texts.append((cx - pen.textlength(detail, font=detail_font) / 2, top + 160, detail, detail_font, SLATE_TEXT))
    glowing_text(img, texts, blur=1.5)
    save_jpeg(img.convert("RGB"), out)
