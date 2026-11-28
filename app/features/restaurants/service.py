
from math import ceil

from app.core.errors import AppError, RepositoryConflictError
from app.features.restaurants.models import Restaurant
from app.features.restaurants.repository import RestaurantRepository

EDITABLE_FIELDS = {
    "name", "type", "cuisine", "location", "price", "image", "imageAlt",
    "tags", "availability", "description", "address", "hours", "gallery", "menu",
}
REQUIRED_FIELDS = {"name", "type", "cuisine", "location", "price", "image"}
STRING_LIMITS = {
    "name": 160, "type": 20, "cuisine": 120, "location": 160, "price": 60,
    "image": 500, "imageAlt": 255, "availability": 160, "address": 255, "hours": 160,
}


class RestaurantService:
    """Restaurant business rules; persistence stays in RestaurantRepository."""

    @staticmethod
    def list_restaurants(params):
        query = (params.get("q") or "").strip()
        place_type = (params.get("type") or "").strip().lower()
        location = (params.get("location") or "").strip()
        category = (params.get("category") or "").strip().lower()
        sort = (params.get("sort") or "rating").strip().lower()

        if len(query) > 100:
            raise AppError("validation_error", "Check the restaurant filters.", 422,
                           {"q": "Search text cannot exceed 100 characters."})
        if place_type not in {"", "restaurant", "cafe"}:
            raise AppError("validation_error", "Check the restaurant filters.", 422,
                           {"type": "Choose restaurant or cafe."})
        if len(location) > 160:
            raise AppError("validation_error", "Check the restaurant filters.", 422,
                           {"location": "Location cannot exceed 160 characters."})
        if category not in {"", "restaurant", "cafe", "fine-dining", "casual-dining", "cafes", "coffee", "brunch"}:
            raise AppError("validation_error", "Check the restaurant filters.", 422,
                           {"category": "Choose a supported category."})
        if category in {"restaurant", "cafe", "cafes"}:
            category_type = "cafe" if category == "cafes" else category
            if place_type and place_type != category_type:
                raise AppError("validation_error", "Check the restaurant filters.", 422,
                               {"category": "Category and type filters must match."})
            place_type = category_type
            category = ""
        if sort not in {"rating", "highest", "lowest", "reviews"}:
            raise AppError("validation_error", "Check the restaurant filters.", 422,
                           {"sort": "Choose rating, lowest, or reviews."})

        page = RestaurantService._query_integer(params.get("page", "1"), "page", minimum=1)
        page_size = RestaurantService._query_integer(
            params.get("pageSize", "6"), "pageSize", minimum=1, maximum=50
        )
        min_rating = None
        if params.get("minRating") not in (None, ""):
            try:
                min_rating = float(params["minRating"])
            except (TypeError, ValueError) as error:
                raise AppError("validation_error", "Check the restaurant filters.", 422,
                               {"minRating": "Enter a rating from 0 to 5."}) from error
            if not 0 <= min_rating <= 5:
                raise AppError("validation_error", "Check the restaurant filters.", 422,
                               {"minRating": "Enter a rating from 0 to 5."})

        restaurants, total_items = RestaurantRepository.list_restaurants(
            query=query,
            place_type=place_type,
            location=location,
            min_rating=min_rating,
            category=category,
            sort=sort,
            page=page,
            page_size=page_size,
        )
        return {
            "items": [RestaurantService.serialize(item) for item in restaurants],
            "page": page,
            "pageSize": page_size,
            "totalItems": total_items,
            "totalPages": ceil(total_items / page_size) if total_items else 0,
        }

    @staticmethod
    def _query_integer(value, field, *, minimum, maximum=None):
        try:
            parsed = int(value)
        except (TypeError, ValueError) as error:
            raise AppError("validation_error", "Check the restaurant filters.", 422,
                           {field: "Enter a whole number."}) from error
        if str(parsed) != str(value).strip() or parsed < minimum or (maximum and parsed > maximum):
            message = f"Choose a number from {minimum} to {maximum}." if maximum else "Enter a positive whole number."
            raise AppError("validation_error", "Check the restaurant filters.", 422,
                           {field: message})
        return parsed

    @staticmethod
    def get_restaurant(restaurant_id):
        restaurant = RestaurantRepository.get_by_id(restaurant_id)
        if not restaurant:
            raise AppError("restaurant_not_found", "Restaurant not found.", 404)
        return RestaurantService.serialize(restaurant)

    @staticmethod
    def create_restaurant(payload):
        RestaurantService._validate_payload(payload, creating=True)
        restaurant = Restaurant(**RestaurantService._model_values(payload))
        try:
            return RestaurantService.serialize(RestaurantRepository.create(restaurant))
        except RepositoryConflictError as error:
            raise AppError("restaurant_conflict", "The restaurant conflicts with existing records.", 409) from error

    @staticmethod
    def update_restaurant(restaurant_id, payload):
        RestaurantService._validate_payload(payload, creating=False)
        restaurant = RestaurantRepository.get_by_id(restaurant_id)
        if not restaurant:
            raise AppError("restaurant_not_found", "Restaurant not found.", 404)
        for field, value in RestaurantService._model_values(payload).items():
            setattr(restaurant, field, value)
        try:
            return RestaurantService.serialize(RestaurantRepository.update(restaurant))
        except RepositoryConflictError as error:
            raise AppError("restaurant_conflict", "The restaurant conflicts with existing records.", 409) from error

    @staticmethod
    def delete_restaurant(restaurant_id):
        restaurant = RestaurantRepository.get_by_id(restaurant_id)
        if not restaurant:
            raise AppError("restaurant_not_found", "Restaurant not found.", 404)
        if RestaurantRepository.has_bookings_or_reviews(restaurant_id):
            raise AppError(
                "restaurant_in_use",
                "This restaurant has bookings or reviews and cannot be deleted.",
                409,
            )
        RestaurantRepository.delete(restaurant)

    @staticmethod
    def serialize(restaurant):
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
            "description": restaurant.description,
            "address": restaurant.address,
            "hours": restaurant.hours,
            "gallery": restaurant.gallery or [],
            "menu": restaurant.menu or [],
        }

    @staticmethod
    def _validate_payload(payload, creating):
        if not isinstance(payload, dict):
            raise AppError("invalid_json", "Send a JSON object in the request body.", 400)
        unknown = set(payload) - EDITABLE_FIELDS
        if unknown:
            raise AppError("validation_error", "The request contains unsupported fields.", 422,
                           {field: "This field cannot be changed here." for field in sorted(unknown)})
        if creating:
            missing = REQUIRED_FIELDS - set(payload)
            if missing:
                raise AppError("validation_error", "Complete the required restaurant fields.", 422,
                               {field: "This field is required." for field in sorted(missing)})
        elif not payload:
            raise AppError("validation_error", "Provide at least one field to update.", 422)

        errors = {}
        for field, limit in STRING_LIMITS.items():
            if field not in payload:
                continue
            value = payload[field]
            if not isinstance(value, str) or not value.strip():
                errors[field] = "This field must be a non-empty string."
            elif len(value.strip()) > limit:
                errors[field] = f"This field cannot exceed {limit} characters."
        if "type" in payload and payload["type"] not in {"restaurant", "cafe"}:
            errors["type"] = "Choose restaurant or cafe."
        for field in ("description",):
            if field in payload and not isinstance(payload[field], str):
                errors[field] = "This field must be a string."
        if "tags" in payload and (
            not isinstance(payload["tags"], list)
            or any(not isinstance(tag, str) for tag in payload["tags"])
        ):
            errors["tags"] = "Tags must be a list of strings."
        for field in ("gallery", "menu"):
            if field in payload and not isinstance(payload[field], list):
                errors[field] = "This field must be a JSON list."
        if errors:
            raise AppError("validation_error", "Check the restaurant details.", 422, errors)

    @staticmethod
    def _model_values(payload):
        values = {key: value.strip() if isinstance(value, str) else value
                  for key, value in payload.items() if key in EDITABLE_FIELDS}
        field_mapping = {"imageAlt": "image_alt"}
        return {field_mapping.get(key, key): value for key, value in values.items()}
