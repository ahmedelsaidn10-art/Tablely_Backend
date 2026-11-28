from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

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
        raise RepositoryConflictError("The restaurant conflicts with existing data.") from error
    except SQLAlchemyError as error:
        db.session.rollback()
        raise RepositoryError("Restaurant data could not be accessed.") from error


class RestaurantRepository:
    """All database operations for restaurants live here."""

    @staticmethod
    def list_restaurants(*, query, place_type, location, min_rating, category, sort, page, page_size):
        filters = []

        if query:
            escaped_query = query.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped_query}%"
            searchable_fields = (
                Restaurant.name,
                Restaurant.type,
                Restaurant.cuisine,
                Restaurant.location,
                Restaurant.price,
                Restaurant.description,
                cast(Restaurant.tags, String),
            )
            filters.append(or_(*(func.lower(field).like(pattern, escape="\\") for field in searchable_fields)))

        if place_type:
            filters.append(Restaurant.type == place_type)
        if location:
            filters.append(func.lower(Restaurant.location) == location.lower())
        if min_rating is not None:
            filters.append(Restaurant.rating >= min_rating)

        if category == "fine-dining":
            filters.append(or_(
                Restaurant.price == "$$$$",
                func.lower(cast(Restaurant.tags, String)).like("%fine dining%"),
                func.lower(Restaurant.cuisine).like("%fine dining%"),
            ))
        elif category == "casual-dining":
            filters.append(Restaurant.type == "restaurant")
            filters.append(or_(
                func.lower(cast(Restaurant.tags, String)).like("%casual dining%"),
                func.lower(Restaurant.cuisine).like("%casual%"),
                func.length(Restaurant.price) <= 3,
            ))
        elif category:
            category_pattern = f"%{category.replace('-', ' ').lower()}%"
            category_fields = (
                Restaurant.name,
                Restaurant.cuisine,
                Restaurant.price,
                cast(Restaurant.tags, String),
            )
            filters.append(or_(*(func.lower(field).like(category_pattern) for field in category_fields)))

        count_statement = select(func.count()).select_from(Restaurant).where(*filters)
        count = _database_call(lambda: db.session.scalar(count_statement)) or 0

        if sort == "lowest":
            ordering = (Restaurant.rating.asc(), Restaurant.name.asc())
        elif sort == "reviews":
            ordering = (Restaurant.review_count.desc(), Restaurant.name.asc())
        else:
            ordering = (Restaurant.rating.desc(), Restaurant.name.asc())

        statement = (
            select(Restaurant)
            .where(*filters)
            .order_by(*ordering)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = _database_call(lambda: db.session.scalars(statement).all())
        return items, count

    @staticmethod
    def get_by_id(restaurant_id):
        return _database_call(lambda: db.session.get(Restaurant, restaurant_id))

    @staticmethod
    def create(restaurant):
        def operation():
            db.session.add(restaurant)
            db.session.commit()
            return restaurant
        return _database_call(operation)

    @staticmethod
    def has_bookings_or_reviews(restaurant_id):
        def operation():
            has_booking = db.session.scalar(
                select(Booking.id).where(Booking.restaurant_id == restaurant_id).limit(1)
            ) is not None
            has_review = db.session.scalar(
                select(Review.id).where(Review.restaurant_id == restaurant_id).limit(1)
            ) is not None
            return has_booking or has_review
        return _database_call(operation)

    @staticmethod
    def update(restaurant):
        def operation():
            db.session.commit()
            return restaurant
        return _database_call(operation)

    @staticmethod
    def delete(restaurant):
        def operation():
            db.session.delete(restaurant)
            db.session.commit()
        return _database_call(operation)
