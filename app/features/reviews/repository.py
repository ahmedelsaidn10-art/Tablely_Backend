from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload

from app.core.errors import RepositoryConflictError, RepositoryError
from app.extensions import db
from app.features.bookings.models import Booking
from app.features.restaurants.models import Restaurant
from app.features.reviews.models import Review


def _database_call(operation):
    try:
        return operation()
    except IntegrityError as error:
        db.session.rollback()
        raise RepositoryConflictError("The review conflicts with an existing record.") from error
    except SQLAlchemyError as error:
        db.session.rollback()
        raise RepositoryError("Review data could not be accessed.") from error


class ReviewRepository:
    """All database operations for reviews live here."""

    @staticmethod
    def get_restaurant(restaurant_id):
        return _database_call(lambda: db.session.get(Restaurant, restaurant_id))

    @staticmethod
    def has_completed_confirmed_booking(user_id, restaurant_id, reservation_date, reservation_time):
        statement = select(Booking.id).where(
            Booking.user_id == user_id,
            Booking.restaurant_id == restaurant_id,
            Booking.status == "confirmed",
            or_(
                Booking.reservation_date < reservation_date,
                (Booking.reservation_date == reservation_date)
                & (Booking.reservation_time <= reservation_time),
            ),
        ).limit(1)
        return _database_call(lambda: db.session.scalar(statement) is not None)

    @staticmethod
    def get_for_user_and_restaurant(user_id, restaurant_id):
        statement = select(Review).where(
            Review.user_id == user_id,
            Review.restaurant_id == restaurant_id,
        )
        return _database_call(lambda: db.session.scalar(statement))

    @staticmethod
    def list_for_restaurant(restaurant_id, page, page_size):
        total_items = _database_call(lambda: db.session.scalar(
            select(func.count()).select_from(Review).where(Review.restaurant_id == restaurant_id)
        )) or 0
        statement = (
            select(Review)
            .options(joinedload(Review.user), joinedload(Review.restaurant))
            .where(Review.restaurant_id == restaurant_id)
            .order_by(Review.created_at.desc(), Review.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        reviews = _database_call(lambda: db.session.scalars(statement).all())
        return reviews, total_items

    @staticmethod
    def list_for_user(user_id, page, page_size):
        total_items = _database_call(lambda: db.session.scalar(
            select(func.count()).select_from(Review).where(Review.user_id == user_id)
        )) or 0
        statement = (
            select(Review)
            .options(joinedload(Review.user), joinedload(Review.restaurant))
            .where(Review.user_id == user_id)
            .order_by(Review.created_at.desc(), Review.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        reviews = _database_call(lambda: db.session.scalars(statement).all())
        return reviews, total_items

    @staticmethod
    def get_for_user(review_id, user_id):
        statement = (
            select(Review)
            .options(joinedload(Review.user), joinedload(Review.restaurant))
            .where(Review.id == review_id, Review.user_id == user_id)
        )
        return _database_call(lambda: db.session.scalar(statement))

    @staticmethod
    def create(review):
        def operation():
            ReviewRepository._lock_restaurant(review.restaurant_id)
            db.session.add(review)
            ReviewRepository._refresh_restaurant_rating(review.restaurant_id)
            db.session.commit()
            return review
        return _database_call(operation)

    @staticmethod
    def update(review):
        def operation():
            ReviewRepository._lock_restaurant(review.restaurant_id)
            ReviewRepository._refresh_restaurant_rating(review.restaurant_id)
            db.session.commit()
            return review
        return _database_call(operation)

    @staticmethod
    def delete(review):
        def operation():
            restaurant_id = review.restaurant_id
            ReviewRepository._lock_restaurant(restaurant_id)
            db.session.delete(review)
            ReviewRepository._refresh_restaurant_rating(restaurant_id)
            db.session.commit()
        return _database_call(operation)

    @staticmethod
    def _lock_restaurant(restaurant_id):
        db.session.execute(
            select(Restaurant.id)
            .where(Restaurant.id == restaurant_id)
            .with_for_update()
        )

    @staticmethod
    def _refresh_restaurant_rating(restaurant_id):
        average, count = db.session.execute(
            select(func.avg(Review.rating), func.count(Review.id))
            .where(Review.restaurant_id == restaurant_id)
        ).one()
        restaurant = db.session.get(Restaurant, restaurant_id)
        if restaurant:
            restaurant.rating = round(float(average or 0), 2)
            restaurant.review_count = count
