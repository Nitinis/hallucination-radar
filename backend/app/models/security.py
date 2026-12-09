"""API key hashing. Only the SHA-256 hex digest is stored, never the key.

shortcut: plain SHA-256 is safe only because keys are high-entropy random
(secrets.token_urlsafe(32)); never use it for user-chosen passwords.
"""
import hashlib
import hmac
import secrets


def generate_api_key() -> str:
    return "halr_" + secrets.token_urlsafe(32)


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def verify_api_key(key: str, key_hash: str) -> bool:
    return hmac.compare_digest(hash_api_key(key), key_hash)
