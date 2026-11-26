"""Things drawn on top of the map on the box's screen, like a note.

Every overlay is a dict with a "type". To add a new kind (initiative order, a
round counter, ...), write a clean function that checks what the page sends and
a draw function, and add both to TYPES. The page stores overlays by name
(for now only "note"), so several can be on screen at once.
"""
from PIL import Image, ImageDraw

from config import SCREEN_H, SCREEN_W
from images import ACCENT, BACKGROUND, TEXT, font

SIDES = ("left", "right")
MARGIN = 12      # from the screen edge, in screen pixels
PADDING = 8      # inside the box
MAX_WIDTH = 420
FONT_SIZE = 24
LINE_HEIGHT = 30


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
    """The note as a small RGBA image: its box with the title and text."""
    measure = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    text_font = font(FONT_SIZE)
    lines = _wrap(measure, note["text"], text_font, MAX_WIDTH - 2 * PADDING)
    title = note.get("title") if note.get("show_title", True) else ""
    if title:
        lines.insert(0, title)
    w = round(max(measure.textlength(line, font=text_font) for line in lines)) + 2 * PADDING
    h = len(lines) * LINE_HEIGHT + 2 * PADDING - (LINE_HEIGHT - FONT_SIZE)

    box = Image.new("RGBA", (w + 1, h + 1), (0, 0, 0, 0))
    pen = ImageDraw.Draw(box)
    pen.rounded_rectangle((0, 0, w, h), radius=6, fill=(*BACKGROUND, 225), outline=(*ACCENT, 255), width=2)
    for i, line in enumerate(lines):
        colour = ACCENT if title and i == 0 else TEXT  # the title stands out in the accent colour
        pen.text((PADDING, PADDING + i * LINE_HEIGHT), line, font=text_font, fill=colour)
    return box


def _draw_note(img, note):
    """Draws the note in the bottom corner on its side, for the players on the near
    long side of the table, and upside down in the opposite top corner, which is the
    same side for the players across the table."""
    box = _note_box(note)
    w, h = box.size
    left = side_of(note) == "left"
    img = img.copy()
    img.alpha_composite(box, (MARGIN if left else SCREEN_W - MARGIN - w, SCREEN_H - MARGIN - h))
    img.alpha_composite(box.rotate(180), (SCREEN_W - MARGIN - w if left else MARGIN, MARGIN))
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
