from datetime import date, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.errors import AppError, RepositoryConflictError
from app.core.models import utc_now
from app.features.bookings.models import Booking
from app.features.bookings.repository import BookingRepository

try:
    CAIRO_TIMEZONE = ZoneInfo("Africa/Cairo")
except ZoneInfoNotFoundError:
    # Windows may not include IANA timezone data; use the machine's local timezone.
    CAIRO_TIMEZONE = datetime.now().astimezone().tzinfo

ALLOWED_FIELDS = {"restaurantId", "date", "time", "guests", "specialRequests"}
MAX_SPECIAL_REQUEST_LENGTH = 2000


class BookingService:
    """Booking rules; database persistence stays in BookingRepository."""

    @staticmethod
    def list_bookings(user_id):
        now = datetime.now(CAIRO_TIMEZONE)
        bookings = BookingRepository.list_for_user(user_id)
        current_local = now.replace(tzinfo=None)
        upcoming, past = [], []
        for booking in bookings:
            appointment = datetime.combine(booking.reservation_date, booking.reservation_time)
            (upcoming if appointment >= current_local else past).append(booking)
        upcoming.sort(key=lambda item: (item.reservation_date, item.reservation_time))
        past.sort(key=lambda item: (item.reservation_date, item.reservation_time), reverse=True)
        return [BookingService.serialize(item) for item in upcoming + past]

    @staticmethod
    def create_booking(user_id, payload):
        BookingService._validate_payload(payload)
        restaurant_id = BookingService._positive_integer(payload.get("restaurantId"), "restaurantId")
        restaurant = BookingRepository.get_restaurant(restaurant_id)
        if not restaurant:
            raise AppError("restaurant_not_found", "Restaurant not found.", 404)

        reservation_date = BookingService._parse_date(payload.get("date"))
        reservation_time = BookingService._parse_time(payload.get("time"))
        now = datetime.now(CAIRO_TIMEZONE)
        appointment = datetime.combine(reservation_date, reservation_time)
        if appointment <= now.replace(tzinfo=None):
            raise AppError("validation_error", "Choose a reservation time in the future.",
                           422, {"date": "The reservation must be in the future."})

        guests = BookingService._positive_integer(payload.get("guests"), "guests")
        if guests > 10:
            raise AppError("validation_error", "Guest count must be from 1 to 10.",
                           422, {"guests": "Choose between 1 and 10 guests."})
        requests = payload.get("specialRequests", "")
        if not isinstance(requests, str):
            raise AppError("validation_error", "Check the booking details.", 422,
                           {"specialRequests": "This field must be text."})
        requests = requests.strip()
        if len(requests) > MAX_SPECIAL_REQUEST_LENGTH:
            raise AppError("validation_error", "Check the booking details.", 422,
                           {"specialRequests": f"This field cannot exceed {MAX_SPECIAL_REQUEST_LENGTH} characters."})

        booking = Booking(
            user_id=user_id, restaurant_id=restaurant_id,
            reservation_date=reservation_date, reservation_time=reservation_time,
            guest_count=guests, special_requests=requests, status="confirmed",
            created_at=utc_now(),
        )
        try:
            booking = BookingRepository.create(booking)
        except RepositoryConflictError as error:
            raise AppError("booking_conflict", "The booking could not be saved.", 409) from error
        return BookingService.serialize(booking)

    @staticmethod
    def cancel_booking(booking_id, user_id):
        booking = BookingRepository.get_for_user(booking_id, user_id)
        if not booking:
            raise AppError("booking_not_found", "Booking not found.", 404)
        if booking.status != "confirmed":
            raise AppError("booking_not_cancellable", "This booking is already cancelled.", 409)
        now = datetime.now(CAIRO_TIMEZONE)
        appointment = datetime.combine(booking.reservation_date, booking.reservation_time)
        if appointment <= now.replace(tzinfo=None):
            raise AppError("booking_not_cancellable",
                           "A booking can only be cancelled before its reservation time.", 409)
        booking.status = "cancelled"
        booking.cancelled_at = utc_now()
        try:
            booking = BookingRepository.update(booking)
        except RepositoryConflictError as error:
            raise AppError("booking_conflict", "The booking could not be cancelled.", 409) from error
        return BookingService.serialize(booking)

    @staticmethod
    def serialize(booking):
        restaurant = booking.restaurant
        return {
            "id": booking.id,
            "restaurantId": booking.restaurant_id,
            "restaurantName": restaurant.name if restaurant else None,
            "restaurantImage": restaurant.image if restaurant else None,
            "restaurantImageAlt": restaurant.image_alt if restaurant else None,
            "restaurantLocation": restaurant.location if restaurant else None,
            "date": booking.reservation_date.isoformat(),
            "time": booking.reservation_time.strftime("%H:%M"),
            "guests": booking.guest_count,
            "specialRequests": booking.special_requests,
            "status": booking.status,
            "createdAt": booking.created_at.isoformat() if booking.created_at else None,
            "updatedAt": booking.updated_at.isoformat() if booking.updated_at else None,
        }

    @staticmethod
    def _validate_payload(payload):
        if not isinstance(payload, dict):
            raise AppError("invalid_json", "Send a JSON object in the request body.", 400)
        unknown = set(payload) - ALLOWED_FIELDS
        if unknown:
            raise AppError("validation_error", "The request contains unsupported fields.",
                           422, {field: "This field cannot be set here." for field in sorted(unknown)})
        errors = {key: "This field is required."
                  for key in ("restaurantId", "date", "time", "guests") if key not in payload}
        if errors:
            raise AppError("validation_error", "Complete the required booking fields.", 422, errors)

    @staticmethod
    def _positive_integer(value, field):
        if isinstance(value, bool):
            raise AppError("validation_error", "Check the booking details.", 422,
                           {field: "Enter a positive integer."})
        try:
            parsed = int(value)
        except (TypeError, ValueError) as error:
            raise AppError("validation_error", "Check the booking details.", 422,
                           {field: "Enter a positive integer."}) from error
        if not isinstance(value, int) and str(parsed) != str(value).strip():
            raise AppError("validation_error", "Check the booking details.", 422,
                           {field: "Enter a whole number."})
        if parsed < 1:
            raise AppError("validation_error", "Check the booking details.", 422,
                           {field: "Enter a positive integer."})
        return parsed

    @staticmethod
    def _parse_date(value):
        if not isinstance(value, str):
            raise AppError("validation_error", "Check the booking details.", 422,
                           {"date": "Use YYYY-MM-DD."})
        try:
            parsed = date.fromisoformat(value)
        except ValueError as error:
            raise AppError("validation_error", "Check the booking details.", 422,
                           {"date": "Use YYYY-MM-DD."}) from error
        if parsed.isoformat() != value:
            raise AppError("validation_error", "Check the booking details.", 422,
                           {"date": "Use YYYY-MM-DD."})
        return parsed

    @staticmethod
    def _parse_time(value):
        if not isinstance(value, str):
            raise AppError("validation_error", "Check the booking details.", 422,
                           {"time": "Use HH:MM in 24-hour time."})
        try:
            parsed = time.fromisoformat(value)
        except ValueError as error:
            raise AppError("validation_error", "Check the booking details.", 422,
                           {"time": "Use HH:MM in 24-hour time."}) from error
        if parsed.second or parsed.microsecond or parsed.tzinfo:
            raise AppError("validation_error", "Check the booking details.", 422,
                           {"time": "Use HH:MM in 24-hour time."})
        return parsed