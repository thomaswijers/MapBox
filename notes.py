"""Saved notes: notes the DM wrote earlier, to put on the screen with one tap."""
from config import NOTES_FILE
from storage import Collection

_notes = Collection(NOTES_FILE)

all_notes = _notes.all  # every note as {id, title, text, side, show_title}, oldest first
delete = _notes.delete


def save(note_id, note):
    """Creates a note (note_id None) or replaces one. `note` comes from overlays.clean.
    Returns its id."""
    return _notes.save(note_id, title=note["title"], text=note["text"], side=note["side"],
                       show_title=note["show_title"])
