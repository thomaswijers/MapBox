"""Backups: every map, session and saved note in one zip file, and adding them back from one.

A restore trusts nothing in the zip: ids, names and files are checked like anything the
page sends, and every picture is checked like an upload."""
import hashlib
import json
import os
import re
import tempfile
import time
import zipfile

import drawing
import effects
import images
import library
import overlays
from config import (GRID_CHOICES, LIBRARY_FILE, MAP_DIR, MAX_MAP_BYTES, NOTES_FILE,
                    SESSIONS_FILE)
from storage import lock, read_json, write_json

ID = re.compile(r"^[0-9a-f]{32}$")  # every id is a uuid4().hex
MAX_JSON_BYTES = 20 * 1024 * 1024
NOT_A_BACKUP = "This isn't a Sheikah Map Tool backup file."


def create():
    """Writes a backup zip to a temporary file and returns its path."""
    fd, path = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    with lock:
        maps = read_json(LIBRARY_FILE, {})
        sessions = read_json(SESSIONS_FILE, {})
        notes = read_json(NOTES_FILE, {})
    # Stored, not compressed: the images are already JPEG/PNG, and the Pi 3 is slow.
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        z.writestr("library.json", json.dumps(maps, indent=2))
        z.writestr("sessions.json", json.dumps(sessions, indent=2))
        z.writestr("notes.json", json.dumps(notes, indent=2))
        for entry in maps.values():
            file = library.image_path(entry)
            if os.path.isfile(file):
                z.write(file, "maps/" + entry["file"])
    return path


def filename():
    return time.strftime("sheikah-map-tool-backup-%Y-%m-%d.zip")


def _read_json(z, name):
    """A {id: dict} file from the zip, with only well-formed ids."""
    info = z.getinfo(name)
    if info.file_size > MAX_JSON_BYTES:
        raise ValueError(NOT_A_BACKUP)
    data = json.loads(z.read(info))
    if not isinstance(data, dict):
        raise ValueError(NOT_A_BACKUP)
    return {key: value for key, value in data.items() if ID.match(key) and isinstance(value, dict)}


def _copy_map(z, map_id, entry):
    """Copies the map's picture out of the zip, checked like an upload. Returns
    (file name, sha256) or None if it's missing or not a usable picture."""
    source = "maps/" + str(entry.get("file", ""))
    try:
        info = z.getinfo(source)
    except KeyError:
        return None
    if info.file_size > MAX_MAP_BYTES:
        return None
    fd, tmp = tempfile.mkstemp(suffix=".tmp", dir=MAP_DIR)
    try:
        digest = hashlib.sha256()
        with z.open(info) as src, os.fdopen(fd, "wb") as out:
            while chunk := src.read(1024 * 1024):  # never the whole picture in memory
                digest.update(chunk)
                out.write(chunk)
        name = map_id + images.check_image(tmp)
        os.replace(tmp, os.path.join(MAP_DIR, name))
        return name, digest.hexdigest()
    except (ValueError, OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
        os.remove(tmp)
        return None


def _added(item):
    """When the item was added, which sets its place in the lists."""
    added = item.get("added")
    return added if isinstance(added, (int, float)) and not isinstance(added, bool) else time.time()


def _clean_map(entry, name, digest):
    """The library entry for a restored map, with every field checked."""
    clean = {"name": library.clean_name(entry.get("name")) or "Untitled map", "file": name,
             "hash": digest, "added": _added(entry),
             "tags": library.clean_tags(entry.get("tags") if isinstance(entry.get("tags"), list) else ""),
             "grid": entry.get("grid") if entry.get("grid") in GRID_CHOICES else "light"}
    try:
        if entry.get("effects"):
            clean["effects"] = effects.clean(entry["effects"], effects.rect_of(clean))
        if entry.get("drawing"):
            clean["drawing"] = drawing.clean(entry["drawing"])
    except ValueError:
        pass  # the map itself is still worth having
    return clean


def restore(zip_file):
    """Adds the maps, sessions and notes from a backup that aren't here yet; never
    overwrites. Returns (maps added, sessions added). Raises ValueError for a file that
    isn't a backup."""
    try:
        z = zipfile.ZipFile(zip_file)
    except zipfile.BadZipFile:
        raise ValueError(NOT_A_BACKUP)
    with z:
        try:
            backup_maps = _read_json(z, "library.json")
            backup_sessions = _read_json(z, "sessions.json")
            backup_notes = _read_json(z, "notes.json")
        except (zipfile.BadZipFile, KeyError, ValueError, RuntimeError, NotImplementedError):
            raise ValueError(NOT_A_BACKUP)
        return _add(z, backup_maps, backup_sessions, backup_notes)


def _add(z, backup_maps, backup_sessions, backup_notes):

    # Copy the pictures first, outside the lock: that's the slow part.
    known = {map_id: entry["hash"] for map_id, entry in read_json(LIBRARY_FILE, {}).items()}
    known_hashes = set(known.values())
    copied = {}
    for map_id, entry in backup_maps.items():
        if map_id in known or entry.get("hash") in known_hashes:
            continue
        result = _copy_map(z, map_id, entry)
        if result:
            copied[map_id] = _clean_map(entry, *result)

    with lock:
        maps = read_json(LIBRARY_FILE, {})
        hashes = {e["hash"] for e in maps.values()}
        maps_added = 0
        for map_id, entry in copied.items():
            if map_id in maps or entry["hash"] in hashes:
                os.remove(library.image_path(entry))  # added meanwhile, or twice in the backup
                continue
            maps[map_id] = entry
            hashes.add(entry["hash"])
            maps_added += 1

        sessions = read_json(SESSIONS_FILE, {})
        sessions_added = 0
        for session_id, session in backup_sessions.items():
            name = " ".join(str(session.get("name", "")).split())[:60]
            map_ids = session.get("maps") if isinstance(session.get("maps"), list) else []
            if session_id in sessions or not name:
                continue
            sessions[session_id] = {"added": _added(session), "name": name,
                                    "maps": list(dict.fromkeys(m for m in map_ids if isinstance(m, str) and m in maps))}
            sessions_added += 1

        notes = read_json(NOTES_FILE, {})
        for note_id, note in backup_notes.items():
            if note_id in notes:
                continue
            try:
                clean = overlays.clean({**note, "type": "note", "id": None})
            except ValueError:
                continue
            if clean["title"]:
                notes[note_id] = {"added": _added(note), "title": clean["title"], "text": clean["text"],
                                  "side": clean["side"], "show_title": clean["show_title"]}

        write_json(LIBRARY_FILE, maps)
        write_json(SESSIONS_FILE, sessions)
        write_json(NOTES_FILE, notes)
    return maps_added, sessions_added
