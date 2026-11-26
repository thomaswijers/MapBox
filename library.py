"""The map library: image files in maps/ with their details in maps/library.json."""
import hashlib
import os
import time
import uuid

import images
from config import GRID_CHOICES, LIBRARY_FILE, MAP_DIR, THUMB_DIR
from storage import lock, read_json, write_json

os.makedirs(THUMB_DIR, exist_ok=True)


def grid_of(entry):
    """The map's grid choice. Maps saved before grid choices only had "has_grid"."""
    grid = entry.get("grid")
    if grid in GRID_CHOICES:
        return grid
    return "none" if entry.get("has_grid") else "light"


def all_maps():
    return [{"tags": [], "added": 0, **entry, "id": map_id, "grid": grid_of(entry)}
            for map_id, entry in read_json(LIBRARY_FILE, {}).items()]


def get(map_id):
    return read_json(LIBRARY_FILE, {}).get(map_id)


def image_path(entry):
    return os.path.join(MAP_DIR, entry["file"])


def thumbnail_path(map_id, entry):
    """The map's small image for the web page, made the first time it's needed."""
    path = os.path.join(THUMB_DIR, map_id + ".jpg")
    if not os.path.isfile(path):
        images.make_thumbnail(image_path(entry), path)
    return path


def add(data, extension, name, tags, grid, allow_duplicate=False):
    """Saves a new map. Returns (new id, None), or for a duplicate
    (None, {"id": ..., "name": ...}) of the map that's already saved."""
    digest = hashlib.sha256(data).hexdigest()
    with lock:
        library = read_json(LIBRARY_FILE, {})
        if not allow_duplicate:
            for existing_id, entry in library.items():
                if entry.get("hash") == digest:
                    return None, {"id": existing_id, "name": entry["name"]}

        map_id = uuid.uuid4().hex
        filename = map_id + extension
        with open(os.path.join(MAP_DIR, filename), "wb") as out:
            out.write(data)
        library[map_id] = {"name": name, "file": filename, "hash": digest,
                           "added": time.time(), "tags": tags, "grid": grid}
        write_json(LIBRARY_FILE, library)
    return map_id, None


def update(map_id, name, tags, grid):
    with lock:
        library = read_json(LIBRARY_FILE, {})
        entry = library[map_id]
        if name:
            entry["name"] = name
        entry["tags"] = tags
        entry["grid"] = grid
        entry.pop("has_grid", None)
        write_json(LIBRARY_FILE, library)


def replace_image(map_id, data, extension):
    """Saves a rotated or cropped version over the map's picture (no copy is kept)."""
    with lock:
        library = read_json(LIBRARY_FILE, {})
        entry = library[map_id]
        old_path = image_path(entry)
        entry["file"] = map_id + extension
        with open(image_path(entry), "wb") as out:
            out.write(data)
        if old_path != image_path(entry) and os.path.isfile(old_path):
            os.remove(old_path)  # it was a PNG and is now a JPEG
        entry["hash"] = hashlib.sha256(data).hexdigest()
        entry.pop("effects", None)  # the squares and lines no longer cover the same spots
        entry.pop("drawing", None)
        write_json(LIBRARY_FILE, library)
    thumbnail = os.path.join(THUMB_DIR, map_id + ".jpg")
    if os.path.isfile(thumbnail):
        os.remove(thumbnail)


def set_extra(map_id, field, value):
    """Saves something drawn on top of a map: "effects" (see effects.py) or
    "drawing" (see drawing.py). An empty value removes it."""
    with lock:
        library = read_json(LIBRARY_FILE, {})
        if value:
            library[map_id][field] = value
        else:
            library[map_id].pop(field, None)
        write_json(LIBRARY_FILE, library)


def delete(map_id):
    with lock:
        library = read_json(LIBRARY_FILE, {})
        entry = library.pop(map_id, None)
        if entry is None:
            return
        for path in (image_path(entry), os.path.join(THUMB_DIR, map_id + ".jpg")):
            if os.path.isfile(path):
                os.remove(path)
        write_json(LIBRARY_FILE, library)


def clean_tags(raw):
    """Splits 'a, b, A' into ['a', 'b']: trimmed, no duplicates, at most 10."""
    tags, seen = [], set()
    for tag in raw.split(","):
        tag = " ".join(tag.split())[:30]
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            tags.append(tag)
    return tags[:10]
