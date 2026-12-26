"""Passwords and tokens. Neither is ever stored as it is."""
import hashlib
import hmac
import secrets
from base64 import b64decode, b64encode

# OWASP's 16 MiB profile for scrypt
COST, BLOCK, PARALLEL = 2**14, 8, 5


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, COST, BLOCK, PARALLEL)
    fields = (COST, BLOCK, PARALLEL, b64encode(salt).decode(), b64encode(digest).decode())
    return "$".join(map(str, ("scrypt", *fields)))


def verify_password(password: str, stored: str) -> bool:
    _, cost, block, parallel, salt, digest = stored.split("$")
    candidate = _scrypt(password, b64decode(salt), int(cost), int(block), int(parallel))
    return hmac.compare_digest(candidate, b64decode(digest))


def new_token() -> tuple[str, bytes]:
    """The token for the client and the hash for the database."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def _scrypt(password: str, salt: bytes, cost: int, block: int, parallel: int) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=cost, r=block, p=parallel, maxmem=2**26, dklen=32
    )
