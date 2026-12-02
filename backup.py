"""Backups: every map, group and saved note in one zip file, and adding them back from one."""
import json
import os
import tempfile
import time
import zipfile

from config import GROUPS_FILE, LIBRARY_FILE, MAP_DIR, NOTES_FILE
from storage import lock, read_json, write_json


def create():
    """Writes a backup zip to a temporary file and returns its path."""
    fd, path = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    with lock:
        library = read_json(LIBRARY_FILE, {})
        groups = read_json(GROUPS_FILE, {})
        notes = read_json(NOTES_FILE, {})
    # Stored, not compressed: the images are already JPEG/PNG, and the Pi 3 is slow.
    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        z.writestr("library.json", json.dumps(library, indent=2))
        z.writestr("groups.json", json.dumps(groups, indent=2))
        z.writestr("notes.json", json.dumps(notes, indent=2))
        for entry in library.values():
            file = os.path.join(MAP_DIR, entry["file"])
            if os.path.isfile(file):
                z.write(file, "maps/" + entry["file"])
    return path


def filename():
    return time.strftime("sheikah-map-tool-backup-%Y-%m-%d.zip")


def restore(zip_file):
    """Adds the maps and groups from a backup that aren't here yet; never overwrites.
    Returns (maps added, groups added). Raises ValueError for a file that isn't a backup."""
    try:
        z = zipfile.ZipFile(zip_file)
        backup_library = json.loads(z.read("library.json"))
        backup_groups = json.loads(z.read("groups.json"))
        # Older backups have no notes.
        backup_notes = json.loads(z.read("notes.json")) if "notes.json" in z.namelist() else {}
    except (zipfile.BadZipFile, KeyError, ValueError):
        raise ValueError("This isn't a Sheikah Map Tool backup file.")

    with lock:
        library = read_json(LIBRARY_FILE, {})
        groups = read_json(GROUPS_FILE, {})
        known_hashes = {e.get("hash") for e in library.values()}
        maps_added = 0
        for map_id, entry in backup_library.items():
            name = os.path.basename(entry.get("file", ""))
            if (map_id in library or entry.get("hash") in known_hashes
                    or not name.lower().endswith((".jpg", ".png"))):
                continue
            try:
                data = z.read("maps/" + name)
            except KeyError:
                continue
            with open(os.path.join(MAP_DIR, name), "wb") as out:
                out.write(data)
            library[map_id] = {**entry, "file": name}
            known_hashes.add(entry.get("hash"))
            maps_added += 1

        groups_added = 0
        for group_id, group in backup_groups.items():
            if group_id not in groups:
                group["maps"] = [m for m in group.get("maps", []) if m in library]
                groups[group_id] = group
                groups_added += 1

        notes = read_json(NOTES_FILE, {})
        for note_id, note in backup_notes.items():
            notes.setdefault(note_id, note)

        write_json(LIBRARY_FILE, library)
        write_json(GROUPS_FILE, groups)
        write_json(NOTES_FILE, notes)
    return maps_added, groups_added
