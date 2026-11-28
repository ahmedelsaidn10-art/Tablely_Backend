from flask import current_app, request
from flask_jwt_extended import get_jwt_identity

from app.core.errors import AppError, RepositoryError
from app.core.responses import error_response, success_response
from app.features.favorites.service import FavoriteService


def _run(action):
    try:
        return action()
    except AppError as error:
        data = {"fields": error.fields} if error.fields else {"code": error.code}
        return error_response(error.message, error.status_code, data)
    except RepositoryError:
        current_app.logger.exception("Favorite database operation failed")
        return error_response("The request could not be completed.", 500)


def _payload():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, error_response("Send a JSON object in the request body.", 400)
    return payload, None


def list_favorites():
    return _run(lambda: success_response(
        "Favorites loaded.",
        FavoriteService.list_favorites(request_user_id(), request.args),
    ))


def add_favorite():
    payload, error = _payload()
    if error:
        return error

    def action():
        favorite, created = FavoriteService.add_favorite(request_user_id(), payload)
        message = "Favorite added." if created else "Restaurant is already in favorites."
        return success_response(message, {"favorite": favorite}, 201 if created else 200)
    return _run(action)


def remove_favorite(restaurant_id):
    return _run(lambda: success_response(
        "Favorite removed.",
        {"favorite": FavoriteService.remove_favorite(request_user_id(), restaurant_id)},
    ))


def request_user_id():
    return get_jwt_identity()
