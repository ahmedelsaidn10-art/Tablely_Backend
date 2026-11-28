from functools import wraps

from flask import Blueprint, current_app
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.core.errors import RepositoryError
from app.core.responses import error_response
from app.features.auth.repository import AuthRepository
from app.features.reviews import controller

reviews_blueprint = Blueprint("reviews", __name__)
restaurant_reviews_blueprint = Blueprint("restaurant_reviews", __name__)


def _verified_user_required(view_function):
    """Require a signed-in account whose email has been verified."""
    @wraps(view_function)
    def wrapped(*args, **kwargs):
        verify_jwt_in_request()
        try:
            user = AuthRepository.get_user_by_id(get_jwt_identity())
        except RepositoryError:
            current_app.logger.exception("Could not check review account verification")
            return error_response("The request could not be completed.", 500)
        if not user:
            return error_response("Sign in to continue.", 401,
                                  {"code": "authentication_required"})
        if not user.email_verified:
            return error_response("Verify your email before using reviews.", 403,
                                  {"code": "email_not_verified"})
        return view_function(*args, **kwargs)
    return wrapped


reviews_blueprint.add_url_rule(
    "/mine", view_func=_verified_user_required(controller.list_my_reviews), methods=["GET"]
)
reviews_blueprint.add_url_rule(
    "/<string:review_id>",
    view_func=_verified_user_required(controller.update_review),
    methods=["PUT"],
)
reviews_blueprint.add_url_rule(
    "/<string:review_id>",
    view_func=_verified_user_required(controller.delete_review),
    methods=["DELETE"],
)
restaurant_reviews_blueprint.add_url_rule(
    "/<int:restaurant_id>/reviews",
    view_func=controller.list_restaurant_reviews,
    methods=["GET"],
)
restaurant_reviews_blueprint.add_url_rule(
    "/<int:restaurant_id>/reviews",
    view_func=_verified_user_required(controller.create_review),
    methods=["POST"],
)
