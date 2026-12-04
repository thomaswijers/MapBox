"""Saves every Sheikah icon of the page as its own SVG file in this folder.

    py static/images/icons/make_icons.py

The page draws its icons inline (so they take the colour of their text); these files
are copies of them, in the icons' own colours, for using anywhere else. Run this again
after changing an icon in templates/index.html or templates/locked.html.
Icons drawn by the styles (static/style/_*.scss) are written out below.
"""
import base64
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
BLUE, SAGE = "#3CD3FC", "#A8CC9C"
page = (PROJECT / "templates" / "index.html").read_text(encoding="utf-8")
lock_page = (PROJECT / "templates" / "locked.html").read_text(encoding="utf-8")
RUNES = base64.b64encode((PROJECT / "static" / "font" / "sheikah-complete.ttf").read_bytes()).decode()


def save(name, svg, colour=BLUE):
    """svg: an <svg ...> element from the page; makes it a stand-alone file in `colour`."""
    svg = re.sub(r'\s(class|aria-hidden)="[^"]*"', "", svg)
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" ', 1)
    svg = svg.replace('stroke="currentColor"', f'stroke="{colour}"').replace('fill="currentColor"', f'fill="{colour}"')
    if "Sheikah Complete" in svg:  # the rune on the Notes icon needs the rune font inside the file
        svg = svg.replace(">", "><style>@font-face{font-family:'Sheikah Complete';"
                          f"src:url(data:font/ttf;base64,{RUNES}) format('truetype')}}</style>", 1)
    svg = re.sub(r"\s*\n\s*", " ", svg)
    (HERE / f"{name}.svg").write_text(svg + "\n", encoding="utf-8", newline="\n")
    print(name)


def svg_after(marker, text=page):
    """The first <svg>…</svg> after `marker`."""
    at = text.index(marker)
    start = at if marker.startswith("<svg") else text.index("<svg", at)
    return text[start:text.index("</svg>", start) + 6]


for tab in ("maps", "sessions", "notes", "effects"):
    save(f"tab-{tab}", svg_after(f'data-tab="{tab}"'))
save("remove", svg_after('class="remove-from-group"'))
save("drag", svg_after('class="drag-handle"'))
save("previous", svg_after('id="session-prev"'))
save("next", svg_after('id="session-next"'))
save("rotate-left", svg_after('id="edit-rot-l"'))
save("rotate-right", svg_after('id="edit-rot-r"'))
save("add", svg_after('id="new-group"'))
save("settings", svg_after('id="settings-btn"'))
save("pen", svg_after('class="fx-icon pen"'))
save("lock", svg_after('<svg class="lock-icon"', lock_page))
right = svg_after('id="map-next"').replace("<path ", '<path fill="currentColor" ', 1)  # the page colours it by CSS
save("arrow-right", right)
left = right.replace("<path ", '<path transform="translate(41 0) scale(-1 1)" ', 1)  # mirrored
save("arrow-left", left)


def drawn(name, inner, colour=BLUE):
    save(name, f'<svg viewBox="0 0 24 24">{inner.replace("@C@", colour)}</svg>', colour)


def dia(x, y, r):
    return f'<path d="M{x} {y - r}l{r} {r}-{r} {r}-{r}-{r}z" fill="@C@"/>'


OCTAGON = '<path d="M6 2h12l4 4v12l-4 4H6l-4-4V6z" fill="none" stroke="@C@" stroke-width="1.6"/>'
drawn("done", '<path d="M3 12.5L5.5 10l4 4L18.5 5 21 7.5 9.5 19z" fill="@C@"/>', SAGE)
drawn("live", dia(12, 12, 10), SAGE)
drawn("erase", '<path d="M12 4l8 8-8 8-8-8z" fill="none" stroke="@C@" stroke-width="1.6" stroke-dasharray="2.6 2"/>'
      '<path d="M9.5 9.5l5 5M14.5 9.5l-5 5" stroke="@C@" stroke-width="1.6"/>')
drawn("erase-area", OCTAGON.replace('stroke-width="1.6"', 'stroke-width="1.6" stroke-dasharray="2.6 2"')
      + "".join(dia(x, y, 2) for x, y in ((8, 8), (16, 8), (8, 16), (16, 16))))
drawn("checkbox", OCTAGON)
drawn("checkbox-ticked", OCTAGON + dia(12, 12, 5.5))
drawn("slider-handle", dia(12, 12, 10))
drawn("loading", '<path d="M12 3l9 9-9 9-9-9z" fill="none" stroke="@C@" stroke-width="2" stroke-opacity="0.3"/>'
      '<path d="M3 12l9-9 9 9" fill="none" stroke="@C@" stroke-width="2"/>')
arrow = re.search(r'<path d="([^"]+)"', (PROJECT / "static" / "images" / "Directional_Arrow.svg").read_text()).group(1)
drawn("dropdown", f'<path fill="@C@" transform="translate(12 12) rotate(90) scale(0.17) translate(-20.5 -50.5)" d="{arrow}"/>')
