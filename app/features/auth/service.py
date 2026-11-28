import re
from datetime import timedelta

from flask import current_app
from flask_jwt_extended import create_access_token

from app.core.email_service import (
    EmailConfigurationError,
    EmailDeliveryError,
    ensure_email_configured,
    send_verification_code,
)
from app.core.errors import AppError
from app.core.models import new_id, utc_now
from app.core.security import (
    generate_otp_code,
    hash_otp_code,
    hash_password,
    verify_otp_code,
    verify_password,
)
from app.features.auth.models import EmailVerificationOtp, User
from app.features.auth.repository import AuthRepository

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
OTP_PATTERN = re.compile(r"^\d{6}$")


class AuthService:
    """Authentication rules; persistence is delegated to AuthRepository."""

    @staticmethod
    def register(payload):
        name = str(payload.get("name") or "").strip()
        email = str(payload.get("email") or "").strip().lower()
        password = payload.get("password")
        errors = {}

        if not name:
            errors["name"] = "Enter your full name."
        elif len(name) < 2 or len(name) > 120:
            errors["name"] = "Your name must contain 2 to 120 characters."
        if not email:
            errors["email"] = "Enter your email address."
        elif len(email) > 254 or not EMAIL_PATTERN.match(email):
            errors["email"] = "Enter a valid email address."
        if not isinstance(password, str) or len(password) < 8:
            errors["password"] = "Use at least 8 characters."
        elif len(password) > 128:
            errors["password"] = "Password cannot exceed 128 characters."
        if errors:
            raise AppError("validation_error", "Check the registration details.", 422, errors)

        try:
            ensure_email_configured()
        except EmailConfigurationError as error:
            raise AppError(
                "email_not_configured",
                "Email delivery is not configured. Add the SMTP settings before registering.",
                503,
            ) from error

        if AuthRepository.get_user_by_email(email):
            raise AppError("email_exists", "An account with this email already exists.", 409)

        now = utc_now()
        code = generate_otp_code()
        user = User(
            id=new_id(),
            full_name=name,
            email=email,
            password_hash=hash_password(password),
        )
        otp = AuthService._new_otp(user.id, code, now)
        AuthRepository.create_user_and_otp(user, otp)
        AuthService._send_otp(email, code)
        return user

    @staticmethod
    def verify_email(payload):
        email = str(payload.get("email") or "").strip().lower()
        code = str(payload.get("code") or "").strip()
        AuthService._validate_email_and_otp(email, code)
        user = AuthRepository.get_user_by_email(email)
        if not user:
            raise AppError("invalid_verification_code", "The verification code is invalid or expired.", 400)
        if user.email_verified:
            raise AppError("email_already_verified", "This email is already verified.", 409)

        now = utc_now()
        otp = AuthRepository.get_active_otp(user.id, now)
        if not otp:
            raise AppError("invalid_verification_code", "The verification code is invalid or expired.", 400)

        max_attempts = current_app.config["OTP_MAX_ATTEMPTS"]
        if otp.attempt_count >= max_attempts:
            raise AppError("otp_attempts_exceeded", "Request a new verification code.", 429)
        if not verify_otp_code(code, otp.otp_hash):
            AuthRepository.record_failed_otp_attempt(otp, now, max_attempts)
            raise AppError("invalid_verification_code", "The verification code is invalid or expired.", 400)

        AuthRepository.verify_user(user, otp, now)
        return user

    @staticmethod
    def resend_verification_code(payload):
        email = str(payload.get("email") or "").strip().lower()
        if not email or len(email) > 254 or not EMAIL_PATTERN.match(email):
            raise AppError(
                "validation_error",
                "Enter a valid email address.",
                422,
                {"email": "Enter a valid email address."},
            )

        user = AuthRepository.get_user_by_email(email)
        if not user or user.email_verified:
            # Use the same result for unknown and verified accounts.
            return False

        try:
            ensure_email_configured()
        except EmailConfigurationError as error:
            raise AppError(
                "email_not_configured",
                "Email delivery is not configured. Add the SMTP settings before resending.",
                503,
            ) from error

        now = utc_now()
        latest_otp = AuthRepository.get_latest_otp(user.id)
        cooldown = current_app.config["OTP_RESEND_COOLDOWN_SECONDS"]
        if latest_otp and (now - latest_otp.created_at).total_seconds() < cooldown:
            raise AppError("otp_resend_limited", "Wait before requesting another code.", 429)

        code = generate_otp_code()
        otp = AuthService._new_otp(user.id, code, now)
        AuthRepository.replace_active_otp(user.id, otp, now)
        AuthService._send_otp(email, code)
        return True

    @staticmethod
    def login(payload):
        email = str(payload.get("email") or "").strip().lower()
        password = payload.get("password")
        errors = {}
        if not email or len(email) > 254 or not EMAIL_PATTERN.match(email):
            errors["email"] = "Enter a valid email address."
        if not isinstance(password, str) or not password:
            errors["password"] = "Enter your password."
        if errors:
            raise AppError("validation_error", "Check your sign-in details.", 422, errors)

        user = AuthRepository.get_user_by_email(email)
        if not user or not verify_password(user.password_hash, password):
            raise AppError("invalid_credentials", "Check your email and password.", 401)
        if not user.email_verified:
            raise AppError("email_not_verified", "Verify your email before signing in.", 403)

        token = create_access_token(identity=user.id)
        return user, token

    @staticmethod
    def get_current_user(user_id):
        user = AuthRepository.get_user_by_id(user_id)
        if not user:
            raise AppError("user_not_found", "The account no longer exists.", 401)
        return user

    @staticmethod
    def _new_otp(user_id, code, now):
        expiry = now + timedelta(seconds=current_app.config["OTP_TTL_SECONDS"])
        return EmailVerificationOtp(
            user_id=user_id,
            otp_hash=hash_otp_code(code),
            expires_at=expiry,
            created_at=now,
        )

    @staticmethod
    def _send_otp(email, code):
        try:
            send_verification_code(email, code)
        except EmailConfigurationError as error:
            raise AppError("email_not_configured", "Email delivery is not configured.", 503) from error
        except EmailDeliveryError as error:
            raise AppError(
                "email_delivery_failed",
                "The account is saved but the verification email could not be sent. Try resending the code.",
                503,
            ) from error

    @staticmethod
    def _validate_email_and_otp(email, code):
        errors = {}
        if not email or len(email) > 254 or not EMAIL_PATTERN.match(email):
            errors["email"] = "Enter a valid email address."
        if not OTP_PATTERN.match(code):
            errors["code"] = "Enter the 6-digit verification code."
        if errors:
            raise AppError("validation_error", "Check the verification details.", 422, errors)
