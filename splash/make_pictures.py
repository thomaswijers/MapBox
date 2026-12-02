"""Draws the pictures of the Sheikah startup screen. Run on the PC, once per change:

    py splash/make_pictures.py

The lines are in SCRIPT. The pictures go to splash/pictures (not in git) and are copied
to the Pi with the rest of this folder. There play.sh only copies them to the screen,
so the Pi draws nothing itself. They are strips of the screen in its own format:
1920 pixels wide, 2 bytes per pixel (RGB565).
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
OUT = HERE / "pictures"
sys.path.insert(0, str(PROJECT))

import images  # noqa: E402  (needs the path above)
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont  # noqa: E402

# "step": a heading in runes with the readable text underneath; orange while it's busy,
# blue when it's done (play.sh decides when). "log": a small dim line in runes.
# "end": the last line, whose runes turn into readable letters.
# The rune font has A-Z, 0-9 and . , ! ? : - &
SCRIPT = [
    ("step", "BOOTING UP SHEIKAH TECHNOLOGY"),
    ("log", "READING ANCIENT ENERGY FROM THE CORE"),
    ("log", "BLUE FLAME FOUND. LIGHTING THE RUNES ONE BY ONE"),
    ("log", "ALIGNING THE EYE"),
    ("log", "ANCIENT GEARS TURNING. ALL IS WELL"),
    ("step", "RESTORING THE SLATE MEMORY"),
    ("log", "UNSEALING OLD STONES. SLEPT FOR 100 YEARS"),
    ("log", "CHECKING THE ARCHIVE FOR DUST"),
    ("log", "THE GUARDIANS ARE AWAKE AND FRIENDLY"),
    ("log", "MEMORY RESTORED"),
    ("step", "OPENING THE TRAVEL GATE"),
    ("log", "TUNING THE TOWER SIGNAL"),
    ("log", "CALLING NEARBY SLATES TO THE TABLE"),
    ("log", "THE GATE IS OPEN. TRAVELLERS MAY ENTER"),
    ("step", "SUMMONING THE MAP ARCHIVE"),
    ("log", "UNROLLING THE MAPS OF MANY WORLDS"),
    ("log", "HIDING THE TRAPS. PLACING THE HEROES"),
    ("log", "ROLLING THE DICE. A NATURAL 20"),
    ("end", "WELCOME, DUNGEON MASTER"),
]
SPACE = "_"  # the S-like rune the Sheikah put between words

W, H = images.SCREEN_W, images.SCREEN_H
LEFT, GAP = 150, 20                     # GAP: extra room above a heading
HEIGHT = {"step": 82, "log": 28, "end": 100}
GLOW_ROOM = 12                          # how far a glow reaches
LOG_CHUNK = 3                           # runes per picture while a small line types

# quieter than the page: soft colours and a faint glow
CYAN, ORANGE = (112, 186, 222), (222, 160, 96)
TEXT, ORANGE_TEXT = (168, 200, 220), (228, 200, 166)
DIM, DIM_FIRST = (44, 88, 132), (70, 124, 166)
BRIGHT = (205, 228, 240)
BLUE_GLOW, ORANGE_GLOW = (40, 130, 190), (190, 100, 30)


def rune_font(size):
    return ImageFont.truetype(str(PROJECT / "static" / "font" / "sheikah-complete.ttf"), size)


# The runes are 6 squares high, so sizes that are a multiple of 6 stay crisp.
BIG_SIZE, SMALL_SIZE, END_SIZE = 30, 12, 48
BIG, SMALL, END = rune_font(BIG_SIZE), rune_font(SMALL_SIZE), rune_font(END_SIZE)
BIG_CELL, SMALL_CELL, END_CELL = 33, 14, 54
NOTE, READ = images.slate_font("text", 24), images.slate_font("title", 53)


def background():
    with Image.open(PROJECT / "static" / "images" / "Background_Texture.jpg") as opened:
        tile = opened.convert("RGBA")
    base = Image.new("RGBA", (W, H))
    for x in range(0, W, tile.width):
        for y in range(0, H, tile.height):
            base.paste(tile, (x, y))
    return base


def layout():
    """The y of every line in SCRIPT, the whole in the middle of the screen."""
    total = sum(HEIGHT[kind] for kind, _ in SCRIPT) + GAP * (sum(kind != "log" for kind, _ in SCRIPT) - 1)
    if total > H - 2 * GLOW_ROOM:
        sys.exit(f"The lines don't fit: {total} of {H} pixels. Remove a line from SCRIPT.")
    ys, y = [], (H - total) // 2
    for n, (kind, _) in enumerate(SCRIPT):
        if n and kind != "log":
            y += GAP
        ys.append(y)
        y += HEIGHT[kind]
    return ys


BASE, YS = background(), layout()


def glow(img, items, colour, strength=0.45):
    """Draws (x, y, text, font, colour) items with a soft, quiet glow under them."""
    mask = Image.new("L", img.size, 0)
    pen = ImageDraw.Draw(mask)
    for x, y, text, font, _ in items:
        pen.text((x, y), text, font=font, fill=255)
    layer = Image.new("RGBA", img.size, (*colour, 0))
    layer.putalpha(mask.filter(ImageFilter.GaussianBlur(5)).point(lambda v: round(v * strength)))
    img.alpha_composite(layer)
    pen = ImageDraw.Draw(img)
    for x, y, text, font, c in items:
        pen.text((x, y), text, font=font, fill=c)


def cursor(pen, x, y, size, colour):
    pen.rectangle((x + 4, y, x + 4 + size // 2, y + size - 1), fill=colour)


def draw_step(n, shown=None, busy=True):
    """Heading `n` with `shown` runes typed, or whole with its readable text."""
    text, y = SCRIPT[n][1], YS[n]
    colour = ORANGE if busy else CYAN
    img = BASE.copy()
    pen = ImageDraw.Draw(img)
    pen.polygon([(LEFT - 36, y + 4), (LEFT - 17, y + 15), (LEFT - 36, y + 26)], fill=colour)
    count = len(text) if shown is None else shown
    items = [(LEFT + i * BIG_CELL, y, ch.replace(" ", SPACE), BIG, colour) for i, ch in enumerate(text[:count])]
    if shown is None:
        readable = text.capitalize().replace("sheikah", "Sheikah") + "..."
        items.append((LEFT, y + 38, readable, NOTE, ORANGE_TEXT if busy else TEXT))
    elif shown < len(text):
        cursor(pen, LEFT + count * BIG_CELL, y, BIG_SIZE, colour)
    glow(img, items, ORANGE_GLOW if busy else BLUE_GLOW)
    return img


def draw_log(n, shown):
    text, y = SCRIPT[n][1], YS[n]
    img = BASE.copy()
    pen = ImageDraw.Draw(img)
    first = len(text.split(" ")[0])
    for i, ch in enumerate(text[:shown]):
        pen.text((LEFT + i * SMALL_CELL, y), ch.replace(" ", SPACE), font=SMALL, fill=DIM_FIRST if i < first else DIM)
    if shown < len(text):
        cursor(pen, LEFT + shown * SMALL_CELL, y, SMALL_SIZE, DIM_FIRST)
    return img


def draw_end(n, shown, decoded):
    text, y = SCRIPT[n][1], YS[n]
    img = BASE.copy()
    pen = ImageDraw.Draw(img)
    items = []
    for i, ch in enumerate(text[:shown]):
        if i < decoded:
            f, colour, dy = READ, BRIGHT, 22
        else:
            f, colour, dy, ch = END, CYAN, 26, ch.replace(" ", SPACE)
        items.append((LEFT + i * END_CELL + (END_CELL - pen.textlength(ch, font=f)) / 2, y + dy, ch, f, colour))
    if decoded < len(text):
        cursor(pen, LEFT + shown * END_CELL, y + 26, END_SIZE, CYAN)
    glow(img, items, BLUE_GLOW)
    return img


def save(img, name, top, bottom):
    """Rows top..bottom of `img` as the screen's own bytes."""
    r, g, b = img.convert("RGB").crop((0, top, W, bottom)).split()
    high = ImageChops.add(r.point(lambda v: v & 0xF8), g.point(lambda v: v >> 5))
    low = ImageChops.add(g.point(lambda v: (v & 0x1C) << 3), b.point(lambda v: v >> 3))
    (OUT / f"{name}.raw").write_bytes(Image.merge("LA", (low, high)).tobytes())


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    save(BASE, "base", 0, H)
    timeline = []  # what play.sh reads: kind, name, first row, number of pictures
    step = 0
    for n, (kind, text) in enumerate(SCRIPT):
        y = YS[n]
        if kind == "step":
            name, top = f"step{step}", y - GLOW_ROOM
            for i in range(len(text)):
                save(draw_step(n, shown=i + 1), f"{name}-{i}", top, y + BIG_SIZE + GLOW_ROOM)
            save(draw_step(n), f"{name}-busy", top, y + HEIGHT["step"])
            save(draw_step(n, busy=False), f"{name}-done", top, y + HEIGHT["step"])
            timeline.append((kind, name, top, len(text)))
            step += 1
        elif kind == "log":
            stops = [*range(LOG_CHUNK, len(text), LOG_CHUNK), len(text)]
            for i, shown in enumerate(stops):
                save(draw_log(n, shown), f"log{n}-{i}", y - 2, y + SMALL_SIZE + 4)
            timeline.append((kind, f"log{n}", y - 2, len(stops)))
        else:
            top, bottom = y + 8, y + HEIGHT["end"]
            for i in range(len(text)):
                save(draw_end(n, i + 1, 0), f"end-{i}", top, bottom)
                save(draw_end(n, len(text), i + 1), f"end-{len(text) + i}", top, bottom)
            timeline.append((kind, "end", top, 2 * len(text)))
    lines = "".join(" ".join(map(str, row)) + "\n" for row in timeline)
    (OUT / "timeline.txt").write_text(lines, newline="\n")
    size = sum(p.stat().st_size for p in OUT.iterdir())
    print(f"{len(list(OUT.iterdir()))} files, {size / 1e6:.0f} MB in {OUT}")


if __name__ == "__main__":
    main()
