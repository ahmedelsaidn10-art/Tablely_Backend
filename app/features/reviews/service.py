from datetime import datetime
from math import ceil
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.errors import AppError, RepositoryConflictError
from app.features.restaurants.service import RestaurantService
from app.features.reviews.models import Review
from app.features.reviews.repository import ReviewRepository

MAX_COMMENT_LENGTH = 500

try:
    CAIRO_TIMEZONE = ZoneInfo("Africa/Cairo")
except ZoneInfoNotFoundError:
    CAIRO_TIMEZONE = datetime.now().astimezone().tzinfo


class ReviewService:
    """Review rules; database persistence stays in ReviewRepository."""

    @staticmethod
    def list_for_restaurant(restaurant_id, params):
        restaurant = ReviewRepository.get_restaurant(restaurant_id)
        if not restaurant:
            raise AppError("restaurant_not_found", "Restaurant not found.", 404)
        page, page_size = ReviewService._pagination(params)
        reviews, total_items = ReviewRepository.list_for_restaurant(restaurant_id, page, page_size)
        return ReviewService._page(reviews, total_items, page, page_size)

    @staticmethod
    def list_for_user(user_id, params):
        page, page_size = ReviewService._pagination(params)
        reviews, total_items = ReviewRepository.list_for_user(user_id, page, page_size)
        return ReviewService._page(reviews, total_items, page, page_size)

    @staticmethod
    def create(user_id, restaurant_id, payload):
        rating, comment = ReviewService._validate_payload(payload, creating=True)
        restaurant = ReviewRepository.get_restaurant(restaurant_id)
        if not restaurant:
            raise AppError("restaurant_not_found", "Restaurant not found.", 404)
        now = datetime.now(CAIRO_TIMEZONE)
        if not ReviewRepository.has_completed_confirmed_booking(
            user_id, restaurant_id, now.date(), now.time().replace(tzinfo=None)
        ):
            raise AppError(
                "booking_required",
                "Write a review after your reservation time has passed.",
                403,
            )
        if ReviewRepository.get_for_user_and_restaurant(user_id, restaurant_id):
            raise AppError("review_already_exists", "You have already reviewed this restaurant.", 409)

        review = Review(
            user_id=user_id,
            restaurant_id=restaurant_id,
            rating=rating,
            comment=comment or "",
        )
        try:
            review = ReviewRepository.create(review)
        except RepositoryConflictError as error:
            raise AppError("review_already_exists", "You have already reviewed this restaurant.", 409) from error
        return ReviewService.serialize(review)

    @staticmethod
    def update(user_id, review_id, payload):
        rating, comment = ReviewService._validate_payload(payload, creating=False)
        review = ReviewRepository.get_for_user(review_id, user_id)
        if not review:
            raise AppError("review_not_found", "Review not found.", 404)
        if rating is not None:
            review.rating = rating
        if comment is not None:
            review.comment = comment
        try:
            review = ReviewRepository.update(review)
        except RepositoryConflictError as error:
            raise AppError("review_conflict", "The review could not be updated.", 409) from error
        return ReviewService.serialize(review)

    @staticmethod
    def delete(user_id, review_id):
        review = ReviewRepository.get_for_user(review_id, user_id)
        if not review:
            raise AppError("review_not_found", "Review not found.", 404)
        restaurant_id = review.restaurant_id
        ReviewRepository.delete(review)
        return {"reviewId": review_id, "restaurantId": restaurant_id}

    @staticmethod
    def serialize(review):
        restaurant = review.restaurant
        user = review.user
        restaurant_data = None
        if restaurant:
            restaurant_data = {
                "id": restaurant.id,
                "name": restaurant.name,
                "type": restaurant.type,
                "cuisine": restaurant.cuisine,
                "location": restaurant.location,
                "image": restaurant.image,
                "imageAlt": restaurant.image_alt,
            }
        return {
            "id": review.id,
            "restaurantId": review.restaurant_id,
            "restaurantName": restaurant.name if restaurant else None,
            "restaurant": restaurant_data,
            "rating": review.rating,
            "comment": review.comment,
            "date": review.created_at.isoformat() if review.created_at else None,
            "updatedAt": review.updated_at.isoformat() if review.updated_at else None,
            "author": user.full_name if user else None,
        }

    @staticmethod
    def _validate_payload(payload, *, creating):
        if not isinstance(payload, dict):
            raise AppError("invalid_json", "Send a JSON object in the request body.", 400)
        allowed = {"rating", "comment"}
        unknown = set(payload) - allowed
        if unknown:
            raise AppError("validation_error", "Check the review details.", 422,
                           {field: "This field cannot be changed here." for field in sorted(unknown)})
        if creating and "rating" not in payload:
            raise AppError("validation_error", "Choose a rating from 1 to 5.", 422,
                           {"rating": "This field is required."})
        if not creating and not payload:
            raise AppError("validation_error", "Provide a rating or comment to update.", 422)

        rating = payload.get("rating")
        if rating is not None:
            if isinstance(rating, bool) or not isinstance(rating, int) or not 1 <= rating <= 5:
                raise AppError("validation_error", "Check the review details.", 422,
                               {"rating": "Choose a whole number from 1 to 5."})

        comment = payload.get("comment")
        if "comment" in payload:
            if comment is None:
                comment = ""
            elif not isinstance(comment, str):
                raise AppError("validation_error", "Check the review details.", 422,
                               {"comment": "This field must be text."})
            else:
                comment = comment.strip()
            if len(comment) > MAX_COMMENT_LENGTH:
                raise AppError("validation_error", "Check the review details.", 422,
                               {"comment": f"This field cannot exceed {MAX_COMMENT_LENGTH} characters."})
        return rating, comment

    @staticmethod
    def _pagination(params):
        page = ReviewService._positive_integer(params.get("page", "1"), "page", maximum=None)
        page_size = ReviewService._positive_integer(
            params.get("pageSize", "6"), "pageSize", maximum=50
        )
        return page, page_size

    @staticmethod
    def _positive_integer(value, field, *, maximum):
        try:
            parsed = int(value)
        except (TypeError, ValueError) as error:
            raise AppError("validation_error", "Check the review pagination.", 422,
                           {field: "Enter a whole number."}) from error
        if str(parsed) != str(value).strip() or parsed < 1 or (maximum and parsed > maximum):
            message = f"Choose a number from 1 to {maximum}." if maximum else "Enter a positive whole number."
            raise AppError("validation_error", "Check the review pagination.", 422,
                           {field: message})
        return parsed

    @staticmethod
    def _page(reviews, total_items, page, page_size):
        return {
            "items": [ReviewService.serialize(review) for review in reviews],
            "page": page,
            "pageSize": page_size,
            "totalItems": total_items,
            "totalPages": ceil(total_items / page_size) if total_items else 0,
        }
