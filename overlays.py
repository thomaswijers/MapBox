"""Things drawn on top of the map on the box's screen, like a note.

Every overlay is a dict with a "type". To add a new kind (initiative order, a
round counter, ...), write a clean function that checks what the page sends and
a draw function, and add both to TYPES. The page stores overlays by name
(for now only "note"), so several can be on screen at once.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import SCREEN_H, SCREEN_W
from images import font

SIDES = ("left", "right")
MARGIN = 12      # from the screen edge to the panel, in screen pixels
PADDING = 10     # inside the panel
MAX_WIDTH = 420
FONT_SIZE = 24
LINE_HEIGHT = 30
GLOW = 12        # room around the panel for the glow and the corner brackets
TITLE_GAP = 6    # extra room under the title, for the line

# The note looks like the web page's Sheikah Slate panels (static/style/_variables.scss):
# navy panel, thin cyan frame with brighter corner brackets, the title in Hylia
# capitals and the text in Roboto italic, both with the slate's blue glow.
PANEL = (10, 22, 40)        # $bg
FRAME = (63, 182, 232)      # $cyan-dim
BRACKET = (95, 210, 255)    # $cyan
TITLE = (95, 210, 255)      # $cyan
TEXT = (205, 238, 255)      # $text
GLOW_COLOURS = ((10, 141, 215), (79, 192, 255))  # $text-glow

FONT_DIR = Path(__file__).parent / "static" / "font"


def _font(file, size):
    """One of the page's own fonts (.woff works with every FreeType), or Pillow's own."""
    try:
        return ImageFont.truetype(str(FONT_DIR / file), size)
    except OSError:
        return font(size)


def _glowing_text(box, lines):
    """Draws (x, y, text, font, colour) lines on `box` with a soft blue glow under them."""
    glow = Image.new("RGBA", box.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(glow)
    for x, y, text, text_font, _ in lines:
        pen.text((x, y), text, font=text_font, fill=(255, 255, 255, 255))
    alpha = glow.getchannel("A")
    for colour, blur, strength, dy in ((GLOW_COLOURS[0], 6, 0.9, 1), (GLOW_COLOURS[1], 4, 0.8, 0)):
        a = alpha.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: round(v * strength))
        layer = Image.new("RGBA", box.size, (*colour, 0))
        layer.putalpha(a)
        box.alpha_composite(layer, (0, dy))
    pen = ImageDraw.Draw(box)
    for x, y, text, text_font, colour in lines:
        pen.text((x, y), text, font=text_font, fill=colour)


# ---------- note: a few lines of text, readable from both long sides ----------

def _clean_note(raw):
    text = "\n".join(line.strip() for line in str(raw.get("text", "")).strip().splitlines())[:200]
    if not text:
        raise ValueError("Type something for the note")
    title = " ".join(str(raw.get("title", "")).split())[:40]
    note = {"type": "note", "title": title, "text": text, "side": side_of(raw),
            "show_title": raw.get("show_title", True) is not False}  # False: the title only names it
    if raw.get("id"):
        note["id"] = str(raw["id"])[:40]  # the saved note it came from, so the page can mark it
    return note


def side_of(note):
    """"left" or "right". Notes saved before sides existed have a corner instead."""
    side = note.get("side") or str(note.get("corner", "")).rpartition("-")[2]
    return side if side in SIDES else "right"


def _wrap(pen, text, text_font, width):
    """Splits text into lines that fit `width` pixels, keeping the user's own line breaks."""
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            attempt = f"{line} {word}".strip()
            if line and pen.textlength(attempt, font=text_font) > width:
                lines.append(line)
                line = word
            else:
                line = attempt
        lines.append(line)
    return lines


def _note_box(note):
    """The note as a small RGBA image: the panel with the title and text, with GLOW
    pixels of room on every side."""
    measure = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    text_font = _font("roboto-latin-400-italic.woff", FONT_SIZE)
    title_font = _font("hyliaserifbeta-regular-webfont.woff", FONT_SIZE)
    lines = [(line, text_font, TEXT) for line in _wrap(measure, note["text"], text_font, MAX_WIDTH - 2 * PADDING)]
    title = note.get("title") if note.get("show_title", True) else ""
    if title:
        lines.insert(0, (title.upper(), title_font, TITLE))
    w = round(max(measure.textlength(line, font=f) for line, f, _ in lines)) + 2 * PADDING
    gap = TITLE_GAP if title else 0
    h = len(lines) * LINE_HEIGHT + 2 * PADDING - (LINE_HEIGHT - FONT_SIZE) + gap

    box = Image.new("RGBA", (w + 2 * GLOW, h + 2 * GLOW), (0, 0, 0, 0))
    pen = ImageDraw.Draw(box)
    x0, y0, x1, y1 = GLOW, GLOW, GLOW + w, GLOW + h
    pen.rectangle((x0, y0, x1, y1), fill=(*PANEL, 225), outline=(*FRAME, 200), width=1)
    # corner brackets, sticking out 4px, like a selected entry in the compendium
    out, arm = 4, 14
    for cx, cy, dx, dy in ((x0 - out, y0 - out, 1, 1), (x1 + out, y0 - out, -1, 1),
                           (x0 - out, y1 + out, 1, -1), (x1 + out, y1 + out, -1, -1)):
        pen.line((cx, cy, cx + dx * arm, cy), fill=BRACKET, width=2)
        pen.line((cx, cy, cx, cy + dy * arm), fill=BRACKET, width=2)
    # a thin line under the title
    if title:
        line_y = y0 + PADDING + LINE_HEIGHT - 3 + gap // 2
        pen.line((x0 + PADDING, line_y, x1 - PADDING, line_y), fill=(*FRAME, 140), width=1)
    _glowing_text(box, [(x0 + PADDING, y0 + PADDING + i * LINE_HEIGHT + (gap if i else 0), line, f, colour)
                        for i, (line, f, colour) in enumerate(lines)])
    return box


def _draw_note(img, note):
    """Draws the note in the bottom corner on its side, for the players on the near
    long side of the table, and upside down in the opposite top corner, which is the
    same side for the players across the table."""
    box = _note_box(note)
    w, h = box.size  # includes GLOW on every side
    edge = MARGIN - GLOW
    left = side_of(note) == "left"
    img = img.copy()
    img.alpha_composite(box, (edge if left else SCREEN_W - edge - w, SCREEN_H - edge - h))
    img.alpha_composite(box.rotate(180), (SCREEN_W - edge - w if left else edge, edge))
    return img


# ---------- all types ----------

TYPES = {
    "note": (_clean_note, _draw_note),
}


def clean(raw):
    """Checks an overlay sent by the page. Raises ValueError if it can't be shown."""
    if not isinstance(raw, dict) or raw.get("type") not in TYPES:
        raise ValueError("Unknown kind of overlay")
    return TYPES[raw["type"]][0](raw)


def draw(img, overlays):
    """Returns the screen image `img` with every overlay drawn on top."""
    img = img.convert("RGBA")
    for overlay in overlays:
        img = TYPES[overlay["type"]][1](img, overlay)
    return img.convert("RGB")
