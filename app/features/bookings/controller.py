from flask import current_app, request
from flask_jwt_extended import get_jwt_identity

from app.core.errors import AppError, RepositoryError
from app.core.responses import error_response, success_response
from app.features.bookings.service import BookingService


def _payload():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, error_response("Send a JSON object in the request body.", 400)
    return payload, None


def _run(action):
    try:
        return action()
    except AppError as error:
        data = {"fields": error.fields} if error.fields else {"code": error.code}
        return error_response(error.message, error.status_code, data)
    except RepositoryError:
        current_app.logger.exception("Booking database operation failed")
        return error_response("The request could not be completed.", 500)


def list_bookings():
    return _run(lambda: success_response(
        "Bookings loaded.",
        {"items": BookingService.list_bookings(get_jwt_identity())},
    ))


def create_booking():
    payload, error = _payload()
    if error:
        return error
    return _run(lambda: success_response(
        "Booking created.",
        {"booking": BookingService.create_booking(get_jwt_identity(), payload)},
        201,
    ))


def cancel_booking(booking_id):
    return _run(lambda: success_response(
        "Booking cancelled.",
        {"booking": BookingService.cancel_booking(booking_id, get_jwt_identity())},
    ))