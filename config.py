"""Settings for the Sheikah Slate. Change the screen values if the monitor is different."""
import os
import shutil

SCREEN_W, SCREEN_H = 1920, 1080
SCREEN_DIAGONAL_IN = 15.6
SQUARE_MM = 25  # one D&D square (1 inch) on the screen

PPI = (SCREEN_W ** 2 + SCREEN_H ** 2) ** 0.5 / SCREEN_DIAGONAL_IN
GRID_PX = round(PPI * SQUARE_MM / 25.4)  # about 139 px on a 15.6" 1080p screen

# How the grid can look. Each line is a narrow line on top of a wider edge in the
# opposite colour, so it shows on any map. Width in screen pixels, colour as
# (R, G, B, opacity 0-255). "light" (White grid) suits most maps, "dark" (Black grid)
# very bright ones.
GRID_STYLES = {
    "light": {"edge": {"width": 4, "color": (0, 0, 0, 130)},
              "line": {"width": 2, "color": (255, 255, 255, 190)}},
    "dark": {"edge": {"width": 4, "color": (255, 255, 255, 110)},
             "line": {"width": 2, "color": (0, 0, 0, 200)}},
    # Like the Sheikah Slate's map: glowing blue lines with crosses where they meet
    # (bright at the map's corners). Every cross has a light edge so it shows on dark
    # maps too. "arm" is half a cross's length. Drawn by draw_sheikah_grid.
    "sheikah": {"kind": "sheikah",
                "glow": {"width": 6, "blur": 3, "color": (60, 190, 245, 110)},
                "line": {"width": 2, "color": (80, 150, 220, 225)},
                "mark_edge": {"width": 3, "color": (225, 245, 255, 140)},
                "cross": {"width": 3, "arm": 11, "color": (15, 45, 90, 245)},
                "corner": {"width": 3, "arm": 11, "color": (60, 211, 252, 255)}},
}
# A map's grid choice: one of the styles above, or "none" for maps with their own grid.
GRID_CHOICES = (*GRID_STYLES, "none")

# Effects the DM can paint on grid squares (fog, fire, ...), as RGBA colours.
# "stripes" draws diagonal lines over the fill, so the map stays visible.
# A square holds at most MAX_EFFECTS_PER_SQUARE; two are split diagonally.
EFFECTS = {
    "fog": {"label": "Fog", "fill": (205, 205, 215, 150)},
    "darkness": {"label": "Darkness", "fill": (5, 5, 10, 225)},
    "fire": {"label": "Fire", "fill": (235, 85, 20, 140)},
    "terrain": {"label": "Difficult terrain", "fill": (120, 85, 40, 60),
                "stripes": (215, 165, 80, 210)},
    "magic": {"label": "Magic zone", "fill": (200, 165, 235, 135)},  # pastel lilac
}
MAX_EFFECTS_PER_SQUARE = 2
STRIPE_GAP = 20   # screen pixels between stripes
STRIPE_WIDTH = 5

THUMB_W = 480  # width of the small images in the map list
MAX_IMAGE_SIDE = 4096  # widest or tallest map picture accepted (the page sends at most 1920)
MAX_MAP_BYTES = 25 * 1024 * 1024

# The Pi's own Wi-Fi network (made by deploy/setup-hotspot.sh).
HOSTAPD_CONF = "/etc/hostapd/hostapd.conf"
HOTSPOT_ADDRESS = "10.42.0.1"
HOTSPOT_NAME = "sheikahmaptool.lan"  # points at HOTSPOT_ADDRESS (deploy/dnsmasq-mapbox.conf)

# The PIN that opens the page, until it's changed in Settings.
DEFAULT_PIN = "1234"
# After this long without using the page, the PIN is asked again.
PIN_UNLOCK_SECONDS = 10 * 60
# After this many wrong PINs in a row, nobody can try again for PIN_LOCKOUT_SECONDS.
PIN_MAX_TRIES = 5
PIN_LOCKOUT_SECONDS = 60

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MAP_DIR = os.path.join(BASE_DIR, "maps")
THUMB_DIR = os.path.join(MAP_DIR, "thumbs")
CACHE_DIR = os.path.join(BASE_DIR, "cache")
LIBRARY_FILE = os.path.join(MAP_DIR, "library.json")
SESSIONS_FILE = os.path.join(MAP_DIR, "sessions.json")
NOTES_FILE = os.path.join(MAP_DIR, "notes.json")
STATE_FILE = os.path.join(BASE_DIR, "state.json")
# Pictures for the Sheikah Slate's own screens, replaceable with any image (fitted to the
# screen). The welcome and shut-down screens draw their text on top of them.
SCREENS_DIR = os.path.join(BASE_DIR, "static", "screens")
BLANK_PICTURE = os.path.join(SCREENS_DIR, "blank.jpg")
# The blank screen's pictures, in the order the button goes through them. Each has an
# icon with its name in static/images/icons.
BLANK_PICTURES = {"sun": BLANK_PICTURE,
                  "moon": os.path.join(SCREENS_DIR, "blankNight.jpg"),
                  "blood-moon": os.path.join(SCREENS_DIR, "blankBloodMoon.jpg")}
WELCOME_PICTURE = os.path.join(SCREENS_DIR, "welcome.jpg")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")

# fbi is only installed on the Pi; on the PC the app runs without a screen.
ON_PI = shutil.which("fbi") is not None
