from flask import Blueprint

from app.core.authorization import verified_user_required
from app.features.reviews import controller

reviews_blueprint = Blueprint("reviews", __name__)
restaurant_reviews_blueprint = Blueprint("restaurant_reviews", __name__)


reviews_blueprint.add_url_rule(
    "/mine", view_func=verified_user_required(controller.list_my_reviews, "reviews"), methods=["GET"]
)
reviews_blueprint.add_url_rule(
    "/<string:review_id>",
    view_func=verified_user_required(controller.update_review, "reviews"),
    methods=["PUT"],
)
reviews_blueprint.add_url_rule(
    "/<string:review_id>",
    view_func=verified_user_required(controller.delete_review, "reviews"),
    methods=["DELETE"],
)
restaurant_reviews_blueprint.add_url_rule(
    "/<int:restaurant_id>/reviews",
    view_func=controller.list_restaurant_reviews,
    methods=["GET"],
)
restaurant_reviews_blueprint.add_url_rule(
    "/<int:restaurant_id>/reviews",
    view_func=verified_user_required(controller.create_review, "reviews"),
    methods=["POST"],
)
