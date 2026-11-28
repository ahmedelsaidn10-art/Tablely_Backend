import hashlib
import hmac
import secrets

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(password):
    return generate_password_hash(password)


def verify_password(password_hash, password):
    return check_password_hash(password_hash, password)


def generate_otp_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp_code(code):
    secret = current_app.config["SECRET_KEY"]
    return hmac.new(secret.encode("utf-8"), code.encode("ascii"), hashlib.sha256).hexdigest()


def verify_otp_code(code, expected_hash):
    return hmac.compare_digest(hash_otp_code(code), expected_hash)
