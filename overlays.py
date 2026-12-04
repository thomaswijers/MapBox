"""Things drawn on top of the map on the Sheikah Slate's screen, like a note.

Every overlay is a dict with a "type". To add a new kind (initiative order, a
round counter, ...), write a clean function that checks what the page sends and
a draw function, and add both to TYPES. The page stores overlays by name
(for now only "note"), so several can be on screen at once.
"""
from PIL import Image, ImageDraw

from config import SCREEN_H, SCREEN_W
from slate_screens import SLATE_CYAN, SLATE_FRAME, SLATE_TEXT, glowing_text, slate_font, slate_panel

SIDES = ("left", "right")
MARGIN = 12      # from the screen edge to the panel, in screen pixels
PADDING = 10     # inside the panel
MAX_WIDTH = 420
FONT_SIZE = 24
LINE_HEIGHT = 30
GLOW = 12        # room around the panel for the glow and the corner brackets
TITLE_GAP = 6    # extra room under the title, for the line
MAX_CHARS = 200
MAX_LINES = 8    # typed lines, and lines on screen once wrapped

# The note looks like the web page's Sheikah Slate panels: a navy panel with a thin
# cyan frame and corner brackets, the title in Hylia capitals and the text in Roboto
# italic, both glowing (see slate_screens.py).


# ---------- note: a few lines of text, readable from both long sides ----------

def _clean_note(raw):
    lines = [line.strip() for line in str(raw.get("text", "")).strip().splitlines()]
    if not any(lines):
        raise ValueError("Type something for the note")
    if len(lines) > MAX_LINES:
        raise ValueError(f"A note can have at most {MAX_LINES} lines")
    title = " ".join(str(raw.get("title", "")).split())[:40]
    side = raw.get("side")
    note = {"type": "note", "title": title, "text": "\n".join(lines)[:MAX_CHARS],
            "side": side if side in SIDES else "right",
            "show_title": raw.get("show_title", True) is not False}  # False: the title only names it
    if raw.get("id"):
        note["id"] = str(raw["id"])[:40]  # the saved note it came from, so the page can mark it
    return note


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
    text_font = slate_font("text", FONT_SIZE)
    title_font = slate_font("title", FONT_SIZE)
    wrapped = _wrap(measure, note["text"], text_font, MAX_WIDTH - 2 * PADDING)
    if len(wrapped) > MAX_LINES:  # long lines wrap into more; the screen shows the first ones
        wrapped = wrapped[:MAX_LINES - 1] + [wrapped[MAX_LINES - 1] + " ..."]
    lines = [(line, text_font, SLATE_TEXT) for line in wrapped]
    title = note.get("title") if note.get("show_title", True) else ""
    if title:
        lines.insert(0, (title.upper(), title_font, SLATE_CYAN))
    w = round(max(measure.textlength(line, font=f) for line, f, _ in lines)) + 2 * PADDING
    gap = TITLE_GAP if title else 0
    h = len(lines) * LINE_HEIGHT + 2 * PADDING - (LINE_HEIGHT - FONT_SIZE) + gap

    box = Image.new("RGBA", (w + 2 * GLOW, h + 2 * GLOW), (0, 0, 0, 0))
    pen = ImageDraw.Draw(box)
    x0, y0, x1, y1 = GLOW, GLOW, GLOW + w, GLOW + h
    slate_panel(pen, (x0, y0, x1, y1))
    # a thin line under the title
    if title:
        line_y = y0 + PADDING + LINE_HEIGHT - 3 + gap // 2
        pen.line((x0 + PADDING, line_y, x1 - PADDING, line_y), fill=(*SLATE_FRAME, 140), width=1)
    glowing_text(box, [(x0 + PADDING, y0 + PADDING + i * LINE_HEIGHT + (gap if i else 0), line, f, colour)
                        for i, (line, f, colour) in enumerate(lines)])
    return box


def _draw_note(img, note):
    """Draws the note in the bottom corner on its side, for the players on the near
    long side of the table, and upside down in the opposite top corner, which is the
    same side for the players across the table."""
    box = _note_box(note)
    w, h = box.size  # includes GLOW on every side
    edge = MARGIN - GLOW
    left = note["side"] == "left"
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
