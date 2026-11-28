from flask import current_app, request
from flask_jwt_extended import get_jwt_identity

from app.core.errors import AppError, RepositoryError
from app.core.responses import error_response, success_response
from app.features.reviews.service import ReviewService


def _run(action):
    try:
        return action()
    except AppError as error:
        data = {"fields": error.fields} if error.fields else {"code": error.code}
        return error_response(error.message, error.status_code, data)
    except RepositoryError:
        current_app.logger.exception("Review database operation failed")
        return error_response("The request could not be completed.", 500)


def _payload():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, error_response("Send a JSON object in the request body.", 400)
    return payload, None


def list_restaurant_reviews(restaurant_id):
    return _run(lambda: success_response(
        "Reviews loaded.", ReviewService.list_for_restaurant(restaurant_id, request.args)
    ))


def list_my_reviews():
    return _run(lambda: success_response(
        "Your reviews loaded.", ReviewService.list_for_user(get_jwt_identity(), request.args)
    ))


def create_review(restaurant_id):
    payload, error = _payload()
    if error:
        return error
    return _run(lambda: success_response(
        "Review submitted.",
        {"review": ReviewService.create(get_jwt_identity(), restaurant_id, payload)},
        201,
    ))


def update_review(review_id):
    payload, error = _payload()
    if error:
        return error
    return _run(lambda: success_response(
        "Review updated.",
        {"review": ReviewService.update(get_jwt_identity(), review_id, payload)},
    ))


def delete_review(review_id):
    return _run(lambda: success_response(
        "Review deleted.",
        {"review": ReviewService.delete(get_jwt_identity(), review_id)},
    ))
