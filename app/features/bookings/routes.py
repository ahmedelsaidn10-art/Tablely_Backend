from flask import Blueprint

from app.core.authorization import verified_user_required
from app.features.bookings import controller

bookings_blueprint = Blueprint("bookings", __name__)


bookings_blueprint.add_url_rule(
    "", view_func=verified_user_required(controller.list_bookings, "bookings"), methods=["GET"]
)
bookings_blueprint.add_url_rule(
    "", view_func=verified_user_required(controller.create_booking, "bookings"), methods=["POST"]
)
bookings_blueprint.add_url_rule(
    "/<string:booking_id>",
    view_func=verified_user_required(controller.cancel_booking, "bookings"),
    methods=["DELETE"],
)
