import base64
import json
import os

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"SQM1"


def b64e(raw):
    return base64.b64encode(raw).decode("ascii")


def b64d(text):
    return base64.b64decode(text.encode("ascii"))


def derive_key(passkey, salt):
    """Turns the passkey into a 32-byte key. Argon2 is deliberately slow for guessers."""
    return hash_secret_raw(
        secret=passkey.encode("utf-8"), salt=salt,
        time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, type=Type.ID,
    )


def new_data_key():
    return os.urandom(32)


def wrap_key(data_key, passkey):
    """Locks the data key with the passkey. Returns a dict that is safe to store."""
    salt, nonce = os.urandom(16), os.urandom(12)
    kek = derive_key(passkey, salt)
    locked = AESGCM(kek).encrypt(nonce, data_key, b"SQUARE-key")
    return {"salt": b64e(salt), "blob": b64e(nonce + locked)}


def unwrap_key(wrapped, passkey):
    """Returns the data key, or None if the passkey is wrong or the data is damaged."""
    try:
        salt, blob = b64d(wrapped["salt"]), b64d(wrapped["blob"])
        kek = derive_key(passkey, salt)
        return AESGCM(kek).decrypt(blob[:12], blob[12:], b"SQUARE-key")
    except Exception:
        return None


def encrypt_json(data_key, obj):
    nonce = os.urandom(12)
    plain = json.dumps(obj).encode("utf-8")
    return MAGIC + nonce + AESGCM(data_key).encrypt(nonce, plain, b"SQUARE-memory")


def decrypt_json(data_key, blob):
    if not blob.startswith(MAGIC):
        raise ValueError("not a SQUARE memory file")
    try:
        plain = AESGCM(data_key).decrypt(blob[4:16], blob[16:], b"SQUARE-memory")
    except InvalidTag:
        raise ValueError("damaged, or made with a different key")
    return json.loads(plain.decode("utf-8"))