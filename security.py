"""The DM PIN that opens the page, and the secret that signs the login cookie."""
import hashlib
import hmac
import re
import secrets
import threading
import time

from config import DEFAULT_PIN, PIN_LOCKOUT_SECONDS, PIN_MAX_TRIES, SETTINGS_FILE
from storage import lock, read_json, write_json

# PINs are checked one at a time, so sending many at once doesn't guess faster.
_check_lock = threading.Lock()
_wrong_tries = 0
_locked_until = 0.0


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
    """True if `pin` is right. After PIN_MAX_TRIES wrong ones in a row, raises ValueError
    for PIN_LOCKOUT_SECONDS, whatever is tried."""
    global _wrong_tries, _locked_until
    with _check_lock:
        wait = _locked_until - time.time()
        if wait > 0:
            raise ValueError(f"Too many wrong PINs. Try again in {int(wait) + 1} seconds.")
        settings = _settings()
        if "pin_hash" not in settings:
            ok = hmac.compare_digest(pin.encode(), DEFAULT_PIN.encode())
        else:
            ok = hmac.compare_digest(_hash(pin, settings["pin_salt"]), settings["pin_hash"])
        if ok:
            _wrong_tries = 0
            return True
        time.sleep(1)  # makes guessing a 4-digit PIN take hours instead of seconds
        _wrong_tries += 1
        if _wrong_tries >= PIN_MAX_TRIES:
            _wrong_tries = 0
            _locked_until = time.time() + PIN_LOCKOUT_SECONDS
        return False


def valid_new_pin(pin):
    return re.fullmatch(r"[0-9]{4,8}", pin) is not None


def set_pin(pin):
    salt = secrets.token_hex(16)
    with lock:
        settings = read_json(SETTINGS_FILE, {})
        settings["pin_salt"] = salt
        settings["pin_hash"] = _hash(pin, salt)
        write_json(SETTINGS_FILE, settings)
