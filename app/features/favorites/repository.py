from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload

from app.core.errors import RepositoryConflictError, RepositoryError
from app.extensions import db
from app.features.favorites.models import Favorite
from app.features.restaurants.models import Restaurant


def _database_call(operation):
    try:
        return operation()
    except IntegrityError as error:
        db.session.rollback()
        raise RepositoryConflictError("The favorite conflicts with an existing record.") from error
    except SQLAlchemyError as error:
        db.session.rollback()
        raise RepositoryError("Favorite data could not be accessed.") from error


class FavoriteRepository:
    """All database operations for favorites live here."""

    @staticmethod
    def list_for_user(user_id, page, page_size):
        base = select(Favorite).where(Favorite.user_id == user_id)
        total_items = _database_call(
            lambda: db.session.scalar(
                select(func.count()).select_from(Favorite).where(Favorite.user_id == user_id)
            )
        ) or 0
        statement = (
            base.options(joinedload(Favorite.restaurant))
            .order_by(Favorite.created_at.desc(), Favorite.restaurant_id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = _database_call(lambda: db.session.scalars(statement).all())
        return items, total_items

    @staticmethod
    def get_restaurant(restaurant_id):
        return _database_call(lambda: db.session.get(Restaurant, restaurant_id))

    @staticmethod
    def get_for_user(user_id, restaurant_id):
        return _database_call(
            lambda: db.session.get(Favorite, (user_id, restaurant_id))
        )

    @staticmethod
    def create(favorite):
        def operation():
            db.session.add(favorite)
            db.session.commit()
            return favorite
        return _database_call(operation)

    @staticmethod
    def delete(favorite):
        def operation():
            db.session.delete(favorite)
            db.session.commit()
        return _database_call(operation)
