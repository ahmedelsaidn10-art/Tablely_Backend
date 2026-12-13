from functools import wraps

from flask import current_app
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.core.errors import RepositoryError
from app.core.responses import error_response
from app.features.auth.repository import AuthRepository


def verified_user_required(view_function, feature):
    """Require a valid session and a verified email before running a feature."""
    @wraps(view_function)
    def wrapped(*args, **kwargs):
        verify_jwt_in_request()
        try:
            user = AuthRepository.get_user_by_id(get_jwt_identity())
        except RepositoryError:
            current_app.logger.exception("Could not check account verification")
            return error_response("The request could not be completed.", 500)
        if not user:
            return error_response("Sign in to continue.", 401,
                                  {"code": "authentication_required"})
        if not user.email_verified:
            return error_response(
                f"Verify your email before using {feature}.", 403,
                {"code": "email_not_verified"},
            )
        return view_function(*args, **kwargs)
    return wrapped


def admin_required(view_function):
    """Require a valid cookie session belonging to an administrator."""
    @wraps(view_function)
    def wrapped(*args, **kwargs):
        verify_jwt_in_request()
        user = AuthRepository.get_user_by_id(get_jwt_identity())
        if not user:
            return error_response("Your account could not be found.", 401)
        if user.role != "admin":
            return error_response("Administrator access is required.", 403)
        return view_function(*args, **kwargs)

    return wrapped
