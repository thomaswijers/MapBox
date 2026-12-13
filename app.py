"""Sheikah Map Tool web app: upload maps from a phone and show them on the Sheikah Slate's screen."""
import io
import ipaddress
import os
import shutil
import time

from flask import (Flask, abort, after_this_request, jsonify, redirect, render_template,
                   request, send_file, send_from_directory, session)

import backup
import drawing
import effects
import images
import library
import notes
import overlays
import screen
import security
import sessions
from storage import NotFound
from config import (BLANK_PICTURES, CACHE_DIR, EFFECTS, GRID_CHOICES, GRID_PX, GRID_STYLES, HOTSPOT_NAME,
                    MAP_DIR, MAX_EFFECTS_PER_SQUARE, MAX_MAP_BYTES, ON_PI, PIN_UNLOCK_SECONDS,
                    SCREEN_H, SCREEN_W, STRIPE_GAP, STRIPE_WIDTH)

MAX_BACKUP_BYTES = 4 * 1024 ** 3
A_YEAR = 365 * 24 * 3600

app = Flask(__name__)
app.secret_key = security.secret_key()
# Keep the order of EFFECTS for the page, in JSON replies and in the page itself.
app.json.sort_keys = False
app.jinja_env.policies["json.dumps_kwargs"] = {"sort_keys": False}
app.config["MAX_CONTENT_LENGTH"] = MAX_MAP_BYTES + 5 * 1024 ** 2  # a map and its details; /restore allows more
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # other websites can't use the DM's unlocked page
# Browsers re-check static files on every load, so new JavaScript or styles show up
# after a normal reload.
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

SORTS = {
    "newest": (lambda m: m["added"], True),
    "oldest": (lambda m: m["added"], False),
    "az": (lambda m: m["name"].lower(), False),
    "za": (lambda m: m["name"].lower(), True),
}


def css_line(style):
    """A grid line style from config.py in the form the browser preview uses."""
    r, g, b, a = style["color"]
    return {**style, "color": f"rgba({r}, {g}, {b}, {a / 255:.3f})"}


def css_grid(style):
    """A grid style from config.py with every colour in CSS form (other keys as they are)."""
    return {key: css_line(part) if isinstance(part, dict) else part for key, part in style.items()}


# Everything the page's JavaScript needs to know about the Sheikah Slate.
CLIENT_CONFIG = {
    "screen": {"width": SCREEN_W, "height": SCREEN_H},
    "gridPx": GRID_PX,
    "gridStyles": {name: css_grid(s) for name, s in GRID_STYLES.items()},
    "effects": {name: {"label": e["label"], "fill": e["fill"], "stripes": e.get("stripes")}
                for name, e in EFFECTS.items()},
    "stripe": {"gap": STRIPE_GAP, "width": STRIPE_WIDTH},
    "maxEffectsPerSquare": MAX_EFFECTS_PER_SQUARE,
    "maxStrokes": drawing.MAX_STROKES,
    "brushSizes": {"min": drawing.SIZES.start, "max": drawing.SIZES.stop - 1},
    # in image links, so a browser's saved screen images go when the drawing changes
    "renderKey": os.path.basename(screen.RENDER_DIR),
}


def grid_choice(value, default="light"):
    return value if value in GRID_CHOICES else default


def folder_bytes(path):
    return sum(os.path.getsize(os.path.join(folder, name))
               for folder, _, names in os.walk(path) for name in names)


def storage_info():
    """How the memory card is used, for the bar in Settings: maps (with their
    thumbnails and screen images), everything else (the operating system), and free."""
    usage = shutil.disk_usage(MAP_DIR)
    maps = folder_bytes(MAP_DIR) + folder_bytes(CACHE_DIR)
    system = max(usage.used - maps, 0)
    percent = lambda n: 100 * n / usage.total
    return {"free_gb": usage.free / 1e9, "total_gb": usage.total / 1e9,
            "maps_mb": maps / 1e6, "system_gb": system / 1e9,
            "maps_pct": percent(maps), "system_pct": percent(system),
            "used_pct": round(percent(usage.used)), "low": usage.free < 1e9}


def entry_or_404(map_id):
    entry = library.get(map_id)
    if entry is None:
        abort(404)
    return entry


def uploaded_image():
    """The uploaded "file" as (data, extension). Raises ValueError if it's too
    big or not a JPEG or PNG."""
    file = request.files.get("file")
    data = file.read(MAX_MAP_BYTES + 1) if file else b""
    if len(data) > MAX_MAP_BYTES:
        raise ValueError("The image is too big")
    return data, images.check_image(io.BytesIO(data))


# ---------- errors ----------

# A check that fails raises ValueError with a message for the DM; asking for
# something that doesn't exist raises NotFound. Every route answers them the same way.

@app.errorhandler(ValueError)
def bad_request(error):
    return jsonify(message=str(error)), 400


@app.errorhandler(NotFound)
def not_found(error):
    return jsonify(message="That no longer exists. Reload the page."), 404


# ---------- captive portal ----------

@app.before_request
def captive_portal():
    """Phones test their connection by opening a known website, which the Sheikah Slate's
    Wi-Fi points at the Pi (deploy/dnsmasq-mapbox.conf). Redirecting that test to
    Sheikah Map Tool makes the phone show 'Sign in to Wi-Fi network'. To use Sheikah Map Tool in
    Chrome, choose to stay connected in the phone's Wi-Fi options."""
    host = request.host
    if host.startswith("["):
        return None  # an IPv6 address
    name = host.rsplit(":", 1)[0].lower()
    try:
        ipaddress.ip_address(name)
        return None
    except ValueError:
        pass
    if name in ("localhost", HOTSPOT_NAME) or name.endswith(".local"):
        return None
    return redirect(f"http://{HOTSPOT_NAME}/", 302)


# ---------- PIN lock ----------

# What works without the PIN: the lock screen's own files and entering the PIN.
OPEN_ENDPOINTS = {"static", "unlock"}


@app.before_request
def require_pin():
    """Everything shows maps (spoilers!), so the whole page needs the DM PIN.
    Once entered, it counts for this browser until PIN_UNLOCK_SECONDS pass
    without using the page."""
    if request.endpoint in OPEN_ENDPOINTS:
        return None
    if session.get("unlocked_until", 0) < time.time():
        if request.endpoint == "index":
            return render_template("locked.html")
        return jsonify(pin_required=True,
                       message="The PIN has expired. Enter it again to carry on."), 403
    session["unlocked_until"] = time.time() + PIN_UNLOCK_SECONDS
    return None


# ---------- pages and images ----------

@app.get("/")
def index():
    sort = request.args.get("sort")
    if sort not in SORTS:
        sort = "newest"
    tag = request.args.get("tag", "").strip().lower()
    untagged = request.args.get("untagged") == "1"  # the "Uncategorized" filter

    all_maps = library.all_maps()
    all_tags = {}
    for m in all_maps:
        for t in m["tags"]:
            all_tags.setdefault(t.lower(), t)
    all_tags = sorted(all_tags.values(), key=str.lower)
    # "Uncategorized" only helps when some maps have tags and others don't.
    show_untagged = bool(all_tags) and (untagged or any(not m["tags"] for m in all_maps))

    if untagged:
        maps = [m for m in all_maps if not m["tags"]]
    elif tag:
        maps = [m for m in all_maps if tag in (t.lower() for t in m["tags"])]
    else:
        maps = all_maps
    key, reverse = SORTS[sort]
    maps.sort(key=key, reverse=reverse)

    versions = {m["id"]: library.version(m) for m in all_maps}
    session_list = sessions.all_sessions()
    for s in session_list:
        s["maps"] = [m for m in s["maps"] if m in versions]

    current = screen.current_map()
    return render_template(
        "index.html", maps=maps, sort=sort, tag=tag, untagged=untagged, all_tags=all_tags,
        show_untagged=show_untagged, sessions=session_list, current=current, versions=versions,
        sky=screen.state()["sky"], skies=list(BLANK_PICTURES),
        config={**CLIENT_CONFIG, "tags": all_tags, "current": current,
                "maps": [{"id": m["id"], "name": m["name"], "v": versions[m["id"]],
                          "hasEffects": bool(m.get("effects") or m.get("drawing"))} for m in all_maps],
                "sessions": session_list, "overlays": screen.state()["overlays"],
                "notes": notes.all_notes()})


@app.get("/storage")
def storage():
    """How the memory card is used, for Settings (counting the files takes a moment on the Pi)."""
    return jsonify(storage_info())


# Image links carry ?v=, which changes whenever the picture does (see library.version),
# so browsers keep them for good. Without it, they check for a newer one every time.

def image_max_age():
    return A_YEAR if request.args.get("v") else 0


@app.get("/maps/<map_id>")
def map_image(map_id):
    return send_from_directory(MAP_DIR, entry_or_404(map_id)["file"], max_age=image_max_age())


@app.get("/thumbs/<map_id>")
def thumbnail(map_id):
    return send_file(library.thumbnail_path(map_id, entry_or_404(map_id)), max_age=image_max_age())


@app.get("/screen/<map_id>")
def screen_preview(map_id):
    """The image exactly as the Sheikah Slate shows it (?grid= to see another grid choice)."""
    grid = grid_choice(request.args.get("grid"), default=None)
    return send_file(screen.screen_image(map_id, entry_or_404(map_id), grid), max_age=image_max_age())


# ---------- maps ----------

@app.post("/upload")
def upload():
    data, extension = uploaded_image()
    map_id, duplicate_of = library.add(
        data,
        extension=extension,
        name=library.clean_name(request.form.get("name")) or "Untitled map",
        tags=library.clean_tags(request.form.get("tags", "")),
        grid=grid_choice(request.form.get("grid")),
        allow_duplicate=request.form.get("force") == "1",
    )
    if duplicate_of:
        return jsonify(existing=duplicate_of), 409
    screen.prepare_in_background([map_id])
    return jsonify(id=map_id)


@app.post("/edit/<map_id>")
def edit(map_id):
    old_grid = entry_or_404(map_id)["grid"]
    grid = grid_choice(request.form.get("grid"), default=old_grid)
    library.update(map_id,
                   name=library.clean_name(request.form.get("name")),
                   tags=library.clean_tags(request.form.get("tags", "")),
                   grid=grid)
    if grid != old_grid:
        screen.redraw_if_showing(map_id)
    return jsonify(ok=True)


@app.post("/replace/<map_id>")
def replace_image(map_id):
    """Saves the rotated or cropped picture from the Edit dialog over the old one."""
    entry_or_404(map_id)
    library.replace_image(map_id, *uploaded_image())
    screen.forget(map_id)
    screen.redraw_if_showing(map_id)
    screen.prepare_in_background([map_id])
    return jsonify(v=library.version(library.get(map_id)))


@app.post("/delete/<map_id>")
def delete(map_id):
    library.delete(map_id)
    sessions.remove_map(map_id)
    screen.forget(map_id)
    if screen.current_map() == map_id:
        screen.blank()
    return jsonify(ok=True)


# ---------- the screen ----------

@app.post("/show/<map_id>")
def show(map_id):
    entry_or_404(map_id)
    screen.show(map_id)
    return "", 204


@app.post("/blank")
def blank():
    screen.blank()
    return "", 204


@app.post("/sky/<name>")
def sky(name):
    """Picks the blank screen's picture: day, night or blood moon."""
    if name not in BLANK_PICTURES:
        abort(404)
    screen.set_sky(name)
    return "", 204


@app.post("/welcome")
def welcome():
    screen.welcome()
    return "", 204


def overlay_name(name):
    """The page names overlays after their type (for now only "note")."""
    if name not in overlays.TYPES:
        abort(404)
    return name


@app.post("/overlays/<name>")
def set_overlay(name):
    """Puts an overlay (see overlays.py) on the screen, replacing the one with this name."""
    screen.set_overlay(overlay_name(name), overlays.clean(request.get_json(silent=True)))
    return jsonify(ok=True)


@app.post("/overlays/<name>/remove")
def remove_overlay(name):
    screen.remove_overlay(overlay_name(name))
    return jsonify(ok=True)


# ---------- effects on a map's squares ----------

@app.get("/effects/<map_id>")
def get_effects(map_id):
    entry = entry_or_404(map_id)
    rect = effects.rect_of(entry)
    return jsonify(effects=entry.get("effects", {}), drawing=entry.get("drawing", []), rect=rect,
                   grid=entry["grid"], size=effects.grid_size(rect))


@app.post("/effects/<map_id>")
def save_effects(map_id):
    entry = entry_or_404(map_id)
    cleaned = effects.clean((request.get_json(silent=True) or {}).get("effects"), effects.rect_of(entry))
    library.set_extra(map_id, "effects", cleaned)
    screen.redraw_if_showing(map_id)
    return jsonify(ok=True)


@app.post("/drawing/<map_id>")
def save_drawing(map_id):
    entry_or_404(map_id)
    library.set_extra(map_id, "drawing", drawing.clean((request.get_json(silent=True) or {}).get("strokes")))
    screen.redraw_if_showing(map_id)
    return jsonify(ok=True)


# ---------- saved notes ----------

@app.post("/notes")
def save_note():
    data = request.get_json(silent=True) or {}
    note = overlays.clean({**data, "type": "note"})
    if not note["title"]:
        raise ValueError("Give the note a title")
    note_id = notes.save(data.get("id"), note)
    return jsonify(id=note_id, note=note)


@app.post("/notes/<note_id>/delete")
def delete_note(note_id):
    notes.delete(note_id)
    if screen.state()["overlays"].get("note", {}).get("id") == note_id:
        screen.remove_overlay("note")  # the page has no button to hide a note that's gone
    return jsonify(ok=True)


# ---------- sessions ----------

@app.post("/sessions")
def save_session():
    data = request.get_json(silent=True) or {}
    name = " ".join(str(data.get("name", "")).split())[:60]
    if not name:
        raise ValueError("Give the session a name")
    known = {m["id"] for m in library.all_maps()}
    maps = data.get("maps") if isinstance(data.get("maps"), list) else []
    map_ids = [m for m in maps if isinstance(m, str) and m in known]
    session_id = data.get("id")
    return jsonify(id=sessions.save(str(session_id) if session_id else None, name, map_ids))


@app.post("/sessions/<session_id>/delete")
def delete_session(session_id):
    sessions.delete(session_id)
    return jsonify(ok=True)


# ---------- settings ----------

@app.post("/unlock")
def unlock():
    if not security.check_pin(str(request.form.get("pin", ""))):
        return jsonify(message="Wrong PIN, try again."), 403
    session["unlocked_until"] = time.time() + PIN_UNLOCK_SECONDS
    return jsonify(ok=True)


@app.post("/pin")
def change_pin():
    pin = str(request.form.get("pin", ""))
    if not security.valid_new_pin(pin):
        raise ValueError("Use 4 to 8 digits")
    security.set_pin(pin)
    return jsonify(ok=True)


@app.get("/backup")
def download_backup():
    path = backup.create()

    @after_this_request
    def remove_file(response):
        response.call_on_close(lambda: os.remove(path))
        return response

    return send_file(path, as_attachment=True, download_name=backup.filename())


@app.post("/restore")
def restore():
    request.max_content_length = MAX_BACKUP_BYTES  # before reading the upload
    file = request.files.get("file")
    if not file:
        raise ValueError("Choose a backup file")
    maps_added, sessions_added = backup.restore(file.stream)
    screen.prepare_in_background()
    return jsonify(maps=maps_added, sessions=sessions_added)


@app.post("/shutdown")
def shutdown():
    screen.shut_down()
    return jsonify(ok=True)


if __name__ == "__main__":
    screen.prepare_cache()
    screen.reset_after_start()
    screen.prepare_in_background()
    if ON_PI:
        app.run(host="::", port=80)  # "::" accepts IPv6 and IPv4 (some phones use IPv6)
    else:
        # The debugger can run any code, so on the PC only this computer can open the page.
        app.run(host="127.0.0.1", port=5000, debug=True)
