import hashlib
import hmac
import os


class PasswordHasher:
    """Salted PBKDF2-SHA256 hashing (built into Python, nothing to install)."""

    ITERATIONS = 200_000

    def new_salt(self) -> str:
        return os.urandom(16).hex()

    def hash(self, password: str, salt: str) -> str:
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                     bytes.fromhex(salt), self.ITERATIONS)
        return digest.hex()

    def verify(self, password: str, salt: str, expected_hash: str) -> bool:
        # compare_digest takes the same time whether or not it matches
        return hmac.compare_digest(self.hash(password, salt), expected_hash)
