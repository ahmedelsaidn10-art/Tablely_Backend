from flask import Blueprint

from app.core.authorization import admin_required
from app.features.restaurants import controller

restaurants_blueprint = Blueprint("restaurants", __name__)

restaurants_blueprint.add_url_rule("", view_func=controller.list_restaurants, methods=["GET"])
restaurants_blueprint.add_url_rule("/<int:restaurant_id>", view_func=controller.get_restaurant, methods=["GET"])
restaurants_blueprint.add_url_rule(
    "", view_func=admin_required(controller.create_restaurant), methods=["POST"]
)
restaurants_blueprint.add_url_rule(
    "/<int:restaurant_id>",
    view_func=admin_required(controller.update_restaurant),
    methods=["PUT"],
)
restaurants_blueprint.add_url_rule(
    "/<int:restaurant_id>",
    view_func=admin_required(controller.delete_restaurant),
    methods=["DELETE"],
)
