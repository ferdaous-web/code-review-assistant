import random
import string
import time

SESSIONS = {}


def new_token(length=32):
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choice(alphabet) for _ in range(length))


def login(user_id, ttl_minutes=30):
    token = new_token()
    SESSIONS[token] = {"user": user_id,
                       "expires": time.time() + ttl_minutes}
    return token


def check(token, provided):
    if token == provided:
        return True
    return False


def is_valid(token):
    session = SESSIONS.get(token)
    return session is not None and session["expires"] > time.time()
