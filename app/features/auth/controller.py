from flask import current_app, request
from flask_jwt_extended import decode_token, get_jwt, get_jwt_identity, set_access_cookies, unset_jwt_cookies

from app.core.errors import AppError, RepositoryError
from app.core.responses import error_response, success_response
from app.features.auth.service import AuthService


def _safe_user(user):
    return {
        "id": user.id,
        "name": user.full_name,
        "email": user.email,
        "role": user.role,
        "emailVerified": user.email_verified,
        "createdAt": user.created_at.isoformat() if user.created_at else None,
    }


def _payload():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, error_response("Send a JSON object in the request body.", 400)
    return payload, None


def _run(action):
    try:
        return action()
    except AppError as error:
        data = {"fields": error.fields} if error.fields else None
        return error_response(error.message, error.status_code, data)
    except RepositoryError:
        current_app.logger.exception("Authentication database operation failed")
        return error_response("The request could not be completed.", 500)


def register():
    payload, error = _payload()
    if error:
        return error

    def action():
        user = AuthService.register(payload)
        return success_response(
            "Verification code sent.",
            {"user": _safe_user(user)},
            201,
        )

    return _run(action)


def verify_email():
    payload, error = _payload()
    if error:
        return error

    def action():
        user = AuthService.verify_email(payload)
        return success_response("Email verified.", {"user": _safe_user(user)})

    return _run(action)


def resend_verification_code():
    payload, error = _payload()
    if error:
        return error

    def action():
        AuthService.resend_verification_code(payload)
        return success_response(
            "If an unverified account exists, a verification code will be sent."
        )

    return _run(action)


def login():
    payload, error = _payload()
    if error:
        return error

    def action():
        user, token = AuthService.login(payload)
        response, status = success_response(
            "Signed in.",
            {"user": _safe_user(user), "csrfToken": decode_token(token)["csrf"]},
        )
        set_access_cookies(response, token)
        return response, status

    return _run(action)


def logout():
    response, status = success_response("Signed out.")
    unset_jwt_cookies(response)
    return response, status


def current_user():
    def action():
        user = AuthService.get_current_user(get_jwt_identity())
        return success_response(
            "Current user loaded.",
            {"user": _safe_user(user), "csrfToken": get_jwt()["csrf"]},
        )

    return _run(action)
