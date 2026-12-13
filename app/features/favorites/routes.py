from flask import Blueprint

from app.core.authorization import verified_user_required
from app.features.favorites import controller

favorites_blueprint = Blueprint("favorites", __name__)


favorites_blueprint.add_url_rule(
    "", view_func=verified_user_required(controller.list_favorites, "favorites"), methods=["GET"]
)
favorites_blueprint.add_url_rule(
    "", view_func=verified_user_required(controller.add_favorite, "favorites"), methods=["POST"]
)
favorites_blueprint.add_url_rule(
    "/<int:restaurant_id>",
    view_func=verified_user_required(controller.remove_favorite, "favorites"),
    methods=["DELETE"],
)
