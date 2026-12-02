"""
auth.py - passwords, kept safe.

We never store the password itself. We store a random "salt" and a "hash" (a one-way scramble
made with PBKDF2). To check a login we scramble what the student typed in the same way and compare.
"""

import hashlib
import hmac
import os
import re

ITERATIONS = 200_000
MIN_LENGTH = 6
MAX_FAILS = 5          # wrong passwords in a row before the account is locked for a while
LOCK_MINUTES = 5


def normalize_roll(roll):
    return (roll or "").strip().upper()


def check_roll(roll):
    """Return an error message, or None if the roll number looks fine."""
    roll = normalize_roll(roll)
    if not re.fullmatch(r"[A-Z0-9]{4,20}", roll):
        return "Roll number should have only letters and numbers (for example 203N1A0420)."
    return None


def check_new_password(password, confirm):
    """Return an error message, or None if the new password is acceptable."""
    if len(password or "") < MIN_LENGTH:
        return f"Password must be at least {MIN_LENGTH} characters."
    if password != confirm:
        return "The two passwords do not match."
    return None


def same_name(a, b):
    clean = lambda x: " ".join((x or "").split()).casefold()
    return clean(a) == clean(b)


def new_salt():
    return os.urandom(16).hex()


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), ITERATIONS).hex()


def verify(password, salt, stored_hash):
    return hmac.compare_digest(hash_password(password or "", salt), stored_hash)
