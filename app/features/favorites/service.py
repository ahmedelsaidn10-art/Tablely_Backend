from math import ceil

from app.core.errors import AppError, RepositoryConflictError
from app.features.favorites.models import Favorite
from app.features.favorites.repository import FavoriteRepository


class FavoriteService:
    """Favorite rules; database persistence stays in FavoriteRepository."""

    @staticmethod
    def list_favorites(user_id, params):
        page = FavoriteService._query_integer(params.get("page", "1"), "page", maximum=None)
        page_size = FavoriteService._query_integer(
            params.get("pageSize", "6"), "pageSize", maximum=50
        )
        favorites, total_items = FavoriteRepository.list_for_user(user_id, page, page_size)
        items = []
        for favorite in favorites:
            restaurant_data = FavoriteService._serialize_restaurant(favorite)
            restaurant_data["favoriteCreatedAt"] = (
                favorite.created_at.isoformat() if favorite.created_at else None
            )
            items.append(restaurant_data)
        return {
            "items": items,
            "page": page,
            "pageSize": page_size,
            "totalItems": total_items,
            "totalPages": ceil(total_items / page_size) if total_items else 0,
        }

    @staticmethod
    def add_favorite(user_id, payload):
        if not isinstance(payload, dict):
            raise AppError("invalid_json", "Send a JSON object in the request body.", 400)
        if set(payload) != {"restaurantId"}:
            raise AppError(
                "validation_error",
                "Send only the restaurantId field.",
                422,
                {"restaurantId": "This is the only supported field."},
            )
        restaurant_id = FavoriteService._restaurant_id(payload.get("restaurantId"))
        restaurant = FavoriteRepository.get_restaurant(restaurant_id)
        if not restaurant:
            raise AppError("restaurant_not_found", "Restaurant not found.", 404)

        favorite = FavoriteRepository.get_for_user(user_id, restaurant_id)
        if favorite:
            return FavoriteService._serialize_favorite(favorite), False

        favorite = Favorite(user_id=user_id, restaurant_id=restaurant_id)
        try:
            favorite = FavoriteRepository.create(favorite)
        except RepositoryConflictError as error:
            # Treat simultaneous duplicate requests as an already-saved favorite.
            favorite = FavoriteRepository.get_for_user(user_id, restaurant_id)
            if not favorite:
                raise AppError("favorite_conflict", "The favorite could not be saved.", 409) from error
            return FavoriteService._serialize_favorite(favorite), False
        return FavoriteService._serialize_favorite(favorite), True

    @staticmethod
    def remove_favorite(user_id, restaurant_id):
        restaurant_id = FavoriteService._restaurant_id(restaurant_id)
        restaurant = FavoriteRepository.get_restaurant(restaurant_id)
        if not restaurant:
            raise AppError("restaurant_not_found", "Restaurant not found.", 404)
        favorite = FavoriteRepository.get_for_user(user_id, restaurant_id)
        if favorite:
            FavoriteRepository.delete(favorite)
        return {"restaurantId": restaurant_id}

    @staticmethod
    def _serialize_restaurant(favorite):
        restaurant = favorite.restaurant
        return {
            "id": restaurant.id,
            "name": restaurant.name,
            "type": restaurant.type,
            "cuisine": restaurant.cuisine,
            "location": restaurant.location,
            "price": restaurant.price,
            "rating": float(restaurant.rating or 0),
            "reviewCount": restaurant.review_count,
            "image": restaurant.image,
            "imageAlt": restaurant.image_alt,
            "tags": restaurant.tags or [],
            "availability": restaurant.availability,
        }

    @staticmethod
    def _serialize_favorite(favorite):
        return {
            "restaurantId": favorite.restaurant_id,
            "createdAt": favorite.created_at.isoformat() if favorite.created_at else None,
        }

    @staticmethod
    def _restaurant_id(value):
        if isinstance(value, bool):
            raise AppError("validation_error", "Check the favorite details.", 422,
                           {"restaurantId": "Enter a positive integer restaurant ID."})
        try:
            restaurant_id = int(value)
        except (TypeError, ValueError) as error:
            raise AppError("validation_error", "Check the favorite details.", 422,
                           {"restaurantId": "Enter a positive integer restaurant ID."}) from error
        if restaurant_id < 1 or str(restaurant_id) != str(value).strip():
            raise AppError("validation_error", "Check the favorite details.", 422,
                           {"restaurantId": "Enter a positive integer restaurant ID."})
        return restaurant_id

    @staticmethod
    def _query_integer(value, field, *, maximum):
        try:
            parsed = int(value)
        except (TypeError, ValueError) as error:
            raise AppError("validation_error", "Check the favorites pagination.", 422,
                           {field: "Enter a whole number."}) from error
        if str(parsed) != str(value).strip() or parsed < 1 or (maximum and parsed > maximum):
            message = f"Choose a number from 1 to {maximum}." if maximum else "Enter a positive whole number."
            raise AppError("validation_error", "Check the favorites pagination.", 422,
                           {field: message})
        return parsed
