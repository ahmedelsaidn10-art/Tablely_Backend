from flask import current_app, request

from app.core.errors import AppError, RepositoryError
from app.core.responses import error_response, success_response
from app.features.restaurants.service import RestaurantService


def _run(action):
    try:
        return action()
    except AppError as error:
        data = {"fields": error.fields} if error.fields else None
        return error_response(error.message, error.status_code, data)
    except RepositoryError:
        current_app.logger.exception("Restaurant database operation failed")
        return error_response("The request could not be completed.", 500)


def _payload():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, error_response("Send a JSON object in the request body.", 400)
    return payload, None


def list_restaurants():
    return _run(lambda: success_response(
        "Restaurants loaded.", RestaurantService.list_restaurants(request.args)
    ))


def get_restaurant(restaurant_id):
    return _run(lambda: success_response(
        "Restaurant loaded.", {"restaurant": RestaurantService.get_restaurant(restaurant_id)}
    ))


def create_restaurant():
    payload, error = _payload()
    if error:
        return error
    return _run(lambda: success_response(
        "Restaurant created.", {"restaurant": RestaurantService.create_restaurant(payload)}, 201
    ))


def update_restaurant(restaurant_id):
    payload, error = _payload()
    if error:
        return error
    return _run(lambda: success_response(
        "Restaurant updated.",
        {"restaurant": RestaurantService.update_restaurant(restaurant_id, payload)},
    ))


def delete_restaurant(restaurant_id):
    def action():
        RestaurantService.delete_restaurant(restaurant_id)
        return success_response("Restaurant deleted.")
    return _run(action)
