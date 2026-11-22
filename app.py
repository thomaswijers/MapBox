"""Map Box web app: upload maps from a phone and show them on the box's screen."""
import io
import ipaddress
import os
import shutil
import time

from flask import (Flask, abort, after_this_request, jsonify, redirect, render_template,
                   request, send_file, send_from_directory, session, url_for)
from PIL import Image

import backup
import effects
import groups
import library
import notes
import overlays
import screen
import security
from config import (CACHE_DIR, CUSTOM_BLANK_FILE, EFFECTS, GRID_CHOICES, GRID_PX, GRID_STYLES, HOTSPOT_ADDRESS, MAP_DIR, ON_PI,
                    PIN_UNLOCK_SECONDS, SCREEN_H, SCREEN_W, STRIPE_GAP, STRIPE_WIDTH)

MAX_MAP_BYTES = 25 * 1024 * 1024

app = Flask(__name__)
app.secret_key = security.secret_key()
# Keep the order of EFFECTS for the page, in JSON replies and in the page itself.
app.json.sort_keys = False
app.jinja_env.policies["json.dumps_kwargs"] = {"sort_keys": False}
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 ** 3  # room for restoring a big backup
# Browsers re-check static files on every load, so a new app.js or style.css
# shows up after a normal reload.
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
    return {"width": style["width"], "color": f"rgba({r}, {g}, {b}, {a / 255:.3f})"}


# Everything the page's JavaScript needs to know about the box.
CLIENT_CONFIG = {
    "screen": {"width": SCREEN_W, "height": SCREEN_H},
    "gridPx": GRID_PX,
    "gridStyles": {name: {"edge": css_line(s["edge"]), "line": css_line(s["line"])}
                   for name, s in GRID_STYLES.items()},
    "effects": {name: {"label": e["label"], "fill": e["fill"], "stripes": e.get("stripes")}
                for name, e in EFFECTS.items()},
    "stripe": {"gap": STRIPE_GAP, "width": STRIPE_WIDTH},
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


def image_format(data):
    """'JPEG', 'PNG', ... or None if the data isn't an image."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
            return img.format
    except Exception:
        return None


# ---------- captive portal ----------

# Phones that tapped Connect in the sign-in window. Kept in memory: after a
# restart a phone simply gets the sign-in notification again.
connected_phones = set()


def client_ip():
    return (request.remote_addr or "").removeprefix("::ffff:")  # IPv4 arriving on the IPv6 socket


@app.before_request
def captive_portal():
    """Phones test their connection by opening a known website, which the box's
    Wi-Fi points at the Pi (deploy/dnsmasq-mapbox.conf). Redirecting that test to
    Map Box makes the phone show 'Sign in to Wi-Fi network'. Once the phone tapped
    Connect, the test gets the answer meaning 'internet works', so the phone uses
    this Wi-Fi normally and Chrome can open Map Box."""
    host = request.host
    if host.startswith("["):
        return None  # an IPv6 address
    name = host.rsplit(":", 1)[0].lower()
    try:
        ipaddress.ip_address(name)
        return None
    except ValueError:
        pass
    if name == "localhost" or name.endswith(".local"):
        return None
    if client_ip() in connected_phones:
        if "apple" in name:
            return "<HTML><HEAD><TITLE>Success</TITLE></HEAD><BODY>Success</BODY></HTML>"
        if "msft" in name:
            return "Microsoft Connect Test"
        return "", 204
    return redirect(f"http://{HOTSPOT_ADDRESS}/", 302)


@app.post("/connect")
def connect_phone():
    connected_phones.add(client_ip())
    return "", 204


# ---------- PIN lock ----------

# What works without the PIN: the lock screen's own files, entering the PIN,
# and the Connect button of the phone's sign-in window.
OPEN_ENDPOINTS = {"static", "unlock", "connect_phone"}


@app.before_request
def require_pin():
    """Everything shows maps (spoilers!), so the whole page needs the DM PIN.
    Once entered, it counts for this browser until PIN_UNLOCK_SECONDS pass
    without using the page."""
    if request.endpoint in OPEN_ENDPOINTS:
        return None
    if session.get("unlocked_until", 0) < time.time():
        if request.endpoint == "index":
            return render_template("locked.html", hotspot_address=HOTSPOT_ADDRESS)
        return jsonify(pin_required=True,
                       message="The PIN has expired. Reload the page and enter it again."), 403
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

    if untagged:
        maps = [m for m in all_maps if not m["tags"]]
    elif tag:
        maps = [m for m in all_maps if tag in (t.lower() for t in m["tags"])]
    else:
        maps = all_maps
    key, reverse = SORTS[sort]
    maps.sort(key=key, reverse=reverse)

    names = {m["id"]: m["name"] for m in all_maps}
    group_list = groups.all_groups()
    for g in group_list:
        g["maps"] = [m for m in g["maps"] if m in names]

    current = screen.current_map()
    return render_template(
        "index.html", maps=maps, sort=sort, tag=tag, untagged=untagged, all_tags=all_tags,
        groups=group_list, grid_px=GRID_PX, current=current, hotspot_address=HOTSPOT_ADDRESS,
        storage=storage_info(), map_count=len(all_maps),
        custom_blank=os.path.isfile(CUSTOM_BLANK_FILE),
        config={**CLIENT_CONFIG, "tags": all_tags, "current": current,
                "maps": [{"id": m["id"], "name": m["name"], "hasEffects": bool(m.get("effects"))}
                         for m in all_maps],
                "groups": group_list, "overlays": screen.state()["overlays"],
                "notes": notes.all_notes()})


# Map images can be rotated or cropped later, so browsers check for a newer
# version each time (an unchanged image costs only a short "not modified" reply).

@app.get("/maps/<map_id>")
def map_image(map_id):
    return send_from_directory(MAP_DIR, entry_or_404(map_id)["file"], max_age=0)


@app.get("/thumbs/<map_id>")
def thumbnail(map_id):
    return send_file(library.thumbnail_path(map_id, entry_or_404(map_id)), max_age=0)


@app.get("/screen/<map_id>")
def screen_preview(map_id):
    """The image exactly as the box shows it (?grid= to see another grid choice)."""
    grid = grid_choice(request.args.get("grid"), default=None)
    return send_file(screen.screen_image(map_id, entry_or_404(map_id), grid), max_age=0)


# ---------- maps ----------

@app.post("/upload")
def upload():
    file = request.files.get("file")
    data = file.read(MAX_MAP_BYTES + 1) if file else b""
    if len(data) > MAX_MAP_BYTES:
        return jsonify(message="The image is too big"), 413
    fmt = image_format(data)
    if fmt not in ("JPEG", "PNG"):
        return jsonify(message="Not a JPEG or PNG image"), 400

    map_id, duplicate_of = library.add(
        data,
        extension=".png" if fmt == "PNG" else ".jpg",
        name=(request.form.get("name") or "").strip()[:80] or "Untitled map",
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
    old_grid = library.grid_of(entry_or_404(map_id))
    grid = grid_choice(request.form.get("grid"), default=old_grid)
    library.update(map_id,
                   name=(request.form.get("name") or "").strip()[:80],
                   tags=library.clean_tags(request.form.get("tags", "")),
                   grid=grid)
    if grid != old_grid:
        screen.redraw_if_showing(map_id)
    return jsonify(ok=True)


@app.post("/replace/<map_id>")
def replace_image(map_id):
    """Saves the rotated or cropped picture from the Edit dialog over the old one."""
    entry_or_404(map_id)
    file = request.files.get("file")
    data = file.read(MAX_MAP_BYTES + 1) if file else b""
    fmt = image_format(data)
    if len(data) > MAX_MAP_BYTES or fmt not in ("JPEG", "PNG"):
        return jsonify(message="Not a JPEG or PNG image"), 400
    library.replace_image(map_id, data, ".png" if fmt == "PNG" else ".jpg")
    screen.forget(map_id)
    screen.redraw_if_showing(map_id)
    screen.prepare_in_background([map_id])
    return jsonify(ok=True)


@app.post("/delete/<map_id>")
def delete(map_id):
    library.delete(map_id)
    groups.remove_map(map_id)
    screen.forget(map_id)
    if screen.current_map() == map_id:
        screen.blank()
    return jsonify(ok=True)


# ---------- the screen ----------

@app.post("/show/<map_id>")
def show(map_id):
    """?grid=none (or another choice) changes the grid for this one Show."""
    entry_or_404(map_id)
    screen.show(map_id, grid_choice(request.args.get("grid"), default=None))
    return "", 204


@app.post("/blank")
def blank():
    screen.blank()
    return "", 204


@app.post("/welcome")
def welcome():
    screen.welcome()
    return "", 204


@app.get("/blank-screen")
def blank_screen_image():
    """What Blank screen shows, for the preview in Settings."""
    return send_file(screen.blank_image(), max_age=0)


@app.post("/blank-screen")
def set_blank_screen():
    file = request.files.get("file")
    data = file.read(MAX_MAP_BYTES + 1) if file else b""
    if len(data) > MAX_MAP_BYTES or image_format(data) != "JPEG":
        return jsonify(message="Not a JPEG image"), 400
    screen.set_blank_picture(data)
    return jsonify(ok=True)


@app.post("/blank-screen/reset")
def reset_blank_screen():
    screen.set_blank_picture(None)
    return jsonify(ok=True)


@app.post("/overlays/<name>")
def set_overlay(name):
    """Puts an overlay (see overlays.py) on the screen, replacing the one with this name."""
    try:
        overlay = overlays.clean(request.get_json(silent=True))
    except ValueError as e:
        return jsonify(message=str(e)), 400
    screen.set_overlay(name[:30], overlay)
    return jsonify(ok=True)


@app.post("/overlays/<name>/remove")
def remove_overlay(name):
    screen.remove_overlay(name)
    return jsonify(ok=True)


# ---------- effects on a map's squares ----------

@app.get("/effects/<map_id>")
def get_effects(map_id):
    entry = entry_or_404(map_id)
    rect = effects.rect_of(entry)
    return jsonify(effects=entry.get("effects", {}), rect=rect, grid=library.grid_of(entry),
                   size=effects.grid_size(rect))


@app.post("/effects/<map_id>")
def save_effects(map_id):
    entry = entry_or_404(map_id)
    try:
        cleaned = effects.clean((request.get_json(silent=True) or {}).get("effects"),
                                effects.rect_of(entry))
    except ValueError as e:
        return jsonify(message=str(e)), 400
    library.set_effects(map_id, cleaned)
    screen.redraw_if_showing(map_id)
    return jsonify(ok=True)


# ---------- saved notes ----------

@app.post("/notes")
def save_note():
    data = request.get_json(silent=True) or {}
    try:
        note = overlays.clean({**data, "type": "note"})
        note_id = notes.save(data.get("id"), note)
    except ValueError as e:
        return jsonify(message=str(e)), 400
    except KeyError:
        abort(404)
    return jsonify(id=note_id, note=note)


@app.post("/notes/<note_id>/delete")
def delete_note(note_id):
    notes.delete(note_id)
    return jsonify(ok=True)


# ---------- groups ----------

@app.post("/groups")
def save_group():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()[:60]
    if not name:
        return jsonify(message="Give the group a name"), 400
    known = {m["id"] for m in library.all_maps()}
    map_ids = [m for m in data.get("maps", []) if m in known]
    try:
        group_id = groups.save(data.get("id"), name, map_ids)
    except KeyError:
        abort(404)
    return jsonify(id=group_id)


@app.post("/groups/<group_id>/delete")
def delete_group(group_id):
    groups.delete(group_id)
    return jsonify(ok=True)


# ---------- settings ----------

@app.post("/unlock")
def unlock():
    if not security.check_pin(str(request.form.get("pin", ""))):
        return jsonify(message="Wrong PIN"), 403
    session["unlocked_until"] = time.time() + PIN_UNLOCK_SECONDS
    return jsonify(ok=True)


@app.post("/pin")
def change_pin():
    pin = str(request.form.get("pin", ""))
    if not security.valid_new_pin(pin):
        return jsonify(message="Use 4 to 8 digits"), 400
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
    file = request.files.get("file")
    if not file:
        return jsonify(message="Choose a backup file"), 400
    try:
        maps_added, groups_added = backup.restore(file.stream)
    except ValueError as e:
        return jsonify(message=str(e)), 400
    screen.prepare_in_background()
    return jsonify(maps=maps_added, groups=groups_added)


@app.post("/shutdown")
def shutdown():
    screen.shut_down()
    return jsonify(ok=True)


if __name__ == "__main__":
    screen.prepare_cache()
    screen.reset_after_start()
    screen.prepare_in_background()
    # On the Pi "::" accepts IPv6 and IPv4 (Firefox uses IPv6 for dndMapBox.local).
    # On Windows "::" would accept IPv6 only, so the PC keeps "0.0.0.0".
    app.run(host="::" if ON_PI else "0.0.0.0",
            port=80 if ON_PI else 5000,
            debug=not ON_PI)
