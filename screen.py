"""What the Sheikah Slate's monitor shows, using fbi. On the PC it only prints what it would show.

The screen state (state.json) says what's showing and which overlays are on top:
  {"kind": "map" | "blank" | "welcome" | "message",
   "map": map id or None,
   "overlays": {name: overlay},
   "sky": the blank screen's picture, a key of BLANK_PICTURES}
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import threading
import time

from PIL import Image

import effects as map_effects
import images
import library
import overlays as overlay_types
import slate_screens
from config import (BLANK_PICTURE, BLANK_PICTURES, CACHE_DIR, GRID_PX, GRID_STYLES,
                    HOSTAPD_CONF, HOTSPOT_NAME, ON_PI, SCREEN_H, SCREEN_W, STATE_FILE,
                    WELCOME_PICTURE)
from storage import lock, read_json, write_json

# Rendered images are kept in a folder named after the screen and grid settings,
# so changing a setting in config.py automatically means fresh renders.
# Raise DRAWING_VERSION when the way maps are drawn changes, so old renders go too.
DRAWING_VERSION = 4  # 2: the grid's frame is inside the screen; 3: whole squares only; 4: slate legend
_settings_key = repr((SCREEN_W, SCREEN_H, GRID_PX, GRID_STYLES, DRAWING_VERSION))
RENDER_DIR = os.path.join(CACHE_DIR, hashlib.sha1(_settings_key.encode()).hexdigest()[:10])
os.makedirs(RENDER_DIR, exist_ok=True)
SPLASH_PLAYING = "/run/mapbox-splash"  # there while the startup screen plays
SPLASH_READY = "/run/mapbox-splash-ready"  # tells it that the welcome screen is ready
SPLASH_LONGEST_WAIT = 8  # seconds
WITH_OVERLAYS_IMAGE = os.path.join(CACHE_DIR, "with-overlays.jpg")

_render_lock = threading.Lock()  # the Pi 3 is fastest drawing one map at a time
# One change of the screen at a time, from changing the state to showing the image,
# so two quick taps can't show the first one last or write the same file at once.
_screen_lock = threading.RLock()


# ---------- state ----------

def state():
    return {"kind": "blank", "map": None, "overlays": {}, "sky": "sun",
            **read_json(STATE_FILE, {})}


def _update_state(**changes):
    with lock:
        s = state()
        s.update(changes)
        write_json(STATE_FILE, s)
    return s


def current_map():
    """Id of the map on screen, or None."""
    s = state()
    return s["map"] if s["kind"] == "map" else None


# ---------- rendered images ----------

def prepare_cache():
    """Run at start-up: removes everything except renders made with the current settings."""
    for name in os.listdir(CACHE_DIR):
        path = os.path.join(CACHE_DIR, name)
        if path == RENDER_DIR:
            continue
        if os.path.isdir(path):
            shutil.rmtree(path)
        else:
            os.remove(path)


def screen_image(map_id, entry, grid=None):
    """The map fitted to the screen with its grid (or `grid` instead, e.g. "none"), cached."""
    grid = grid or entry["grid"]
    path = os.path.join(RENDER_DIR, f"{map_id}-{grid}.jpg")
    with _render_lock:
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            images.render_for_screen(library.image_path(entry), path, grid)
    return path


def prepare_in_background(map_ids=None):
    """Draws grids and thumbnails ahead of time, so Show is instant and the page loads fast."""
    def work():
        for m in library.all_maps():
            if map_ids is not None and m["id"] not in map_ids:
                continue
            try:
                library.thumbnail_path(m["id"], m)
                screen_image(m["id"], m)
            except (OSError, ValueError):
                pass  # a map deleted meanwhile, or an unreadable file: skip it
    threading.Thread(target=work, daemon=True).start()


def extras_image(map_id, entry):
    """The map with its effects under the grid, its drawing over the grid and the
    effects legend on top, cached. The file name holds a hash of the effects and
    drawing, so a change makes a new render; older ones of this map are removed."""
    grid = entry["grid"]
    extras = {"effects": entry.get("effects", {}), "drawing": entry.get("drawing", [])}
    key = hashlib.sha1(json.dumps(extras, sort_keys=True).encode()).hexdigest()[:10]
    path = os.path.join(RENDER_DIR, f"{map_id}-{grid}-fx{key}.jpg")
    if os.path.isfile(path) and os.path.getsize(path) > 0:
        return path
    fitted_path = screen_image(map_id, entry, "none")  # effects go under the grid lines
    with _render_lock:
        for old in glob.glob(os.path.join(RENDER_DIR, f"{map_id}-*-fx*.jpg")):
            os.remove(old)
        rect = map_effects.rect_of(entry)
        with Image.open(fitted_path) as fitted:
            img = images.draw_effects(fitted, rect, extras["effects"])
        img = images.draw_grid(img, rect, grid)
        img = images.draw_strokes(img, extras["drawing"])
        images.save_jpeg(slate_screens.draw_effect_legend(img, extras["effects"]), path)
    return path


def forget(map_id):
    """Removes the cached screen images of a map that was deleted or changed."""
    for path in glob.glob(os.path.join(RENDER_DIR, f"{map_id}-*.jpg")):
        os.remove(path)


# ---------- the Slate's own screens ----------

def _cached(prefix, key, make):
    """A screen image made by make(path), kept in RENDER_DIR under a name holding a
    hash of `key`, so it's only drawn again when something in `key` changed."""
    digest = hashlib.sha1(repr(key).encode()).hexdigest()[:10]
    path = os.path.join(RENDER_DIR, f"{prefix}-{digest}.jpg")
    with _render_lock:
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            for old in glob.glob(os.path.join(RENDER_DIR, f"{prefix}-*.jpg")):
                os.remove(old)
            make(path)
    return path


def blank_image(sky="sun"):
    """The blank screen: one of BLANK_PICTURES fitted to the screen."""
    picture = BLANK_PICTURES[sky]
    return _cached(f"sky_{sky}", os.path.getmtime(picture),
                   lambda path: images.render_for_screen(picture, path, "none"))


def welcome_image():
    """How to join the Sheikah Slate's Wi-Fi and open the page, on static/screens/welcome.jpg."""
    ssid, password = hotspot_details()
    return _cached("welcome", (ssid, password, HOTSPOT_NAME, os.path.getmtime(WELCOME_PICTURE)),
                   lambda path: slate_screens.welcome_screen(path, ssid, password, HOTSPOT_NAME))


def shut_down_image():
    return _cached("shut-down", os.path.getmtime(BLANK_PICTURE),
                   lambda path: slate_screens.message_screen(
                       path, "Shutting down",
                       "Unplug the Sheikah Slate when the green light on the Pi stops blinking."))


def hotspot_details():
    """(Wi-Fi name, password) of the Sheikah Slate's hotspot, or (None, None) if there isn't one."""
    if not ON_PI:
        return "Sheikah Slate", "example-password"  # so the PC shows what the Sheikah Slate will show
    settings = {}
    try:
        with open(HOSTAPD_CONF, encoding="utf-8") as fh:
            for line in fh:
                key, _, value = line.rstrip("\n").partition("=")
                settings[key] = value
    except OSError:
        pass
    return settings.get("ssid"), settings.get("wpa_passphrase")


# ---------- what's on screen ----------

def _refresh():
    """Puts the current state on the screen: the map (with its effects) or blank
    screen, with the overlays on top. Call it holding _screen_lock."""
    s = state()
    entry = library.get(s["map"]) if s["kind"] == "map" else None
    if s["kind"] == "map" and entry is None:
        s = _update_state(kind="blank", map=None)  # the map was deleted

    if s["kind"] == "welcome":
        _display(welcome_image())
        return
    if s["kind"] == "map":
        has_extras = entry.get("effects") or entry.get("drawing")
        base = extras_image(s["map"], entry) if has_extras else screen_image(s["map"], entry)
    else:
        base = blank_image(s["sky"])

    on_top = list(s["overlays"].values())
    if on_top:
        has_legend = s["kind"] == "map" and bool(slate_screens.legend_names(entry.get("effects", {})))
        with Image.open(base) as opened:
            images.save_jpeg(overlay_types.draw(opened.convert("RGB"), on_top, has_legend), WITH_OVERLAYS_IMAGE)
        base = WITH_OVERLAYS_IMAGE
    _display(base)


def _change(**changes):
    """Changes the state and shows it."""
    with _screen_lock:
        _update_state(**changes)
        _refresh()


def show(map_id):
    """Shows a map with its own grid choice."""
    _change(kind="map", map=map_id)


def blank():
    _change(kind="blank", map=None)


def set_sky(sky):
    """Picks the blank screen's picture (a key of BLANK_PICTURES), and shows it if the screen is blank."""
    with _screen_lock:
        if _update_state(sky=sky)["kind"] == "blank":
            _refresh()


def welcome():
    """Shows how to join the Sheikah Slate's Wi-Fi and open the page."""
    with _screen_lock:
        welcome_image()  # drawn before the startup screen is told to finish
        finish_splash()
        _change(kind="welcome", map=None)


def redraw_if_showing(map_id):
    """After a map's picture, grid, effects or drawing changed, update the screen if it's showing."""
    with _screen_lock:
        if current_map() == map_id:
            _refresh()


def _change_overlays(change):
    """Saves change(overlays) and redraws, if the screen shows a map or the blank screen."""
    with _screen_lock:
        s = _update_state(overlays=change(state()["overlays"]))
        if s["kind"] in ("map", "blank"):
            _refresh()


def set_overlay(name, overlay):
    _change_overlays(lambda current: {**current, name: overlay})


def remove_overlay(name):
    _change_overlays(lambda current: {k: v for k, v in current.items() if k != name})


def finish_splash():
    """While the startup screen plays (splash/play.sh), lets it show its last line before
    the welcome screen replaces it. Any other time this does nothing."""
    if not os.path.exists(SPLASH_PLAYING):
        return
    open(SPLASH_READY, "w").close()
    end = time.monotonic() + SPLASH_LONGEST_WAIT
    while os.path.exists(SPLASH_PLAYING) and time.monotonic() < end:
        time.sleep(0.1)


def reset_after_start():
    """After a reboot the screen shows the login text, so show the welcome screen instead.
    If only the app restarted, fbi is still showing the last map: leave it."""
    if ON_PI and subprocess.run(["pgrep", "-x", "fbi"], stdout=subprocess.DEVNULL).returncode == 0:
        return
    welcome()


def shut_down():
    with _screen_lock:
        _display(shut_down_image())
        _update_state(kind="message", map=None)
    if ON_PI:
        subprocess.Popen(["systemctl", "poweroff"])
    else:
        print("Would shut down the Pi now")


def _display(path):
    if not ON_PI:
        print("Would show on the Pi screen:", path)
        return
    subprocess.run(["pkill", "fbi"])
    # fbi needs the console as input, otherwise it exits after a second.
    with open("/dev/tty1") as tty:
        subprocess.Popen(["fbi", "-T", "1", "-a", "--noverbose", path],
                         stdin=tty, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
