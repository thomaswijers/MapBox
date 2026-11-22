"""The DM PIN that protects deleting, restoring and shutting down."""
import hashlib
import hmac
import secrets
import time

from config import DEFAULT_PIN, SETTINGS_FILE
from storage import lock, read_json, write_json


def _settings():
    """settings.json, created on first use with a random secret for the login cookie."""
    with lock:
        settings = read_json(SETTINGS_FILE, {})
        if "secret_key" not in settings:
            settings["secret_key"] = secrets.token_hex(32)
            write_json(SETTINGS_FILE, settings)
        return settings


def secret_key():
    return _settings()["secret_key"]


def _hash(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 100_000).hex()


def check_pin(pin):
    settings = _settings()
    if "pin_hash" not in settings:
        ok = hmac.compare_digest(pin, DEFAULT_PIN)
    else:
        ok = hmac.compare_digest(_hash(pin, settings["pin_salt"]), settings["pin_hash"])
    if not ok:
        time.sleep(1)  # makes guessing a 4-digit PIN take hours instead of seconds
    return ok


def valid_new_pin(pin):
    return pin.isdigit() and 4 <= len(pin) <= 8


def set_pin(pin):
    salt = secrets.token_hex(16)
    with lock:
        settings = read_json(SETTINGS_FILE, {})
        settings["pin_salt"] = salt
        settings["pin_hash"] = _hash(pin, salt)
        write_json(SETTINGS_FILE, settings)
