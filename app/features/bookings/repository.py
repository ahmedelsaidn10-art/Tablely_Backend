from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import selectinload

from app.core.errors import RepositoryConflictError, RepositoryError
from app.extensions import db
from app.features.bookings.models import Booking
from app.features.restaurants.models import Restaurant


def _database_call(operation):
    try:
        return operation()
    except IntegrityError as error:
        db.session.rollback()
        raise RepositoryConflictError("The booking conflicts with existing data.") from error
    except SQLAlchemyError as error:
        db.session.rollback()
        raise RepositoryError("Booking data could not be accessed.") from error


class BookingRepository:
    """All database operations for bookings live here."""

    @staticmethod
    def get_restaurant(restaurant_id):
        return _database_call(lambda: db.session.get(Restaurant, restaurant_id))

    @staticmethod
    def list_for_user(user_id):
        statement = (
            select(Booking)
            .options(selectinload(Booking.restaurant))
            .where(Booking.user_id == user_id, Booking.status == "confirmed")
            .order_by(Booking.reservation_date.asc(), Booking.reservation_time.asc())
        )
        return _database_call(lambda: db.session.scalars(statement).all())

    @staticmethod
    def get_for_user(booking_id, user_id):
        statement = (
            select(Booking)
            .options(selectinload(Booking.restaurant))
            .where(Booking.id == booking_id, Booking.user_id == user_id)
        )
        return _database_call(lambda: db.session.scalar(statement))

    @staticmethod
    def create(booking):
        def operation():
            db.session.add(booking)
            db.session.commit()
            return booking
        return _database_call(operation)

    @staticmethod
    def update(booking):
        def operation():
            db.session.commit()
            return booking
        return _database_call(operation)