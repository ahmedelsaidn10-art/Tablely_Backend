from functools import wraps

from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.core.responses import error_response
from app.features.auth.repository import AuthRepository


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
