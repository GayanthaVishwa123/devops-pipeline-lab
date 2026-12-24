import secrets
import string

_ALPHABET = string.ascii_letters + string.digits


def generate_short_code() -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(7))
