import os
import certifi
from datetime import timedelta

from sqlalchemy import URL


def env_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def is_vercel_deployment():
    """Identify production and preview deployments on Vercel."""
    return os.getenv("VERCEL_ENV", "").strip().lower() in {"production", "preview"}


def get_frontend_origins():
    # Keep local origins out of deployed CORS allowlists.
    local_origins = [] if is_vercel_deployment() else [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    configured_origins = [
        origin.strip().rstrip("/")
        for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
        if origin.strip()
    ]
    return list(dict.fromkeys(local_origins + configured_origins))


class Config:
    """Shared application settings loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY")
    API_PREFIX = os.getenv("API_PREFIX", "/api/v1")
    SQLALCHEMY_DATABASE_URI = URL.create(
        drivername="mysql+mysqlconnector",
        username=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "tablely_db"),
        query={"charset": "utf8mb4"},
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "connect_args": {
            "ssl_ca": os.getenv("MYSQL_SSL_CA") or certifi.where(),
            "ssl_verify_cert": True,
            "ssl_verify_identity": True,
        },
    }
    # JWTs are delivered only in cookies. Keep the token out of JavaScript storage.
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or SECRET_KEY
    JWT_TOKEN_LOCATION = ["cookies"]
    JWT_ACCESS_COOKIE_NAME = os.getenv("JWT_ACCESS_COOKIE_NAME", "tablely_access_token")
    JWT_COOKIE_HTTPONLY = env_bool("JWT_COOKIE_HTTPONLY", True)
    JWT_COOKIE_SECURE = env_bool("JWT_COOKIE_SECURE", is_vercel_deployment())
    JWT_COOKIE_SAMESITE = os.getenv(
        "JWT_COOKIE_SAMESITE", "None" if is_vercel_deployment() else "Lax"
    )
    JWT_COOKIE_PATH = os.getenv("JWT_COOKIE_PATH", "/")
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_ACCESS_CSRF_HEADER_NAME = "X-CSRF-TOKEN"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)

    FRONTEND_ORIGINS = get_frontend_origins()

    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = env_bool("MAIL_USE_TLS", True)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "")
    MAIL_TIMEOUT = int(os.getenv("MAIL_TIMEOUT", "15"))

    OTP_TTL_SECONDS = int(os.getenv("OTP_TTL_SECONDS", "600"))
    OTP_RESEND_COOLDOWN_SECONDS = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60"))
    OTP_MAX_ATTEMPTS = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
