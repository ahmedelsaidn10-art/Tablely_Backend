from flask import Blueprint
from flask_jwt_extended import jwt_required

from app.features.auth import controller

auth_blueprint = Blueprint("auth", __name__)


auth_blueprint.add_url_rule("/register", view_func=controller.register, methods=["POST"])
auth_blueprint.add_url_rule("/verify-email", view_func=controller.verify_email, methods=["POST"])
auth_blueprint.add_url_rule("/resend-otp", view_func=controller.resend_verification_code, methods=["POST"])
auth_blueprint.add_url_rule("/login", view_func=controller.login, methods=["POST"])
auth_blueprint.add_url_rule("/logout", view_func=jwt_required()(controller.logout), methods=["POST"])
auth_blueprint.add_url_rule("/me", view_func=jwt_required()(controller.current_user), methods=["GET"])
