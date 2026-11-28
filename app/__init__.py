from flask import Flask, current_app
from flask_jwt_extended.exceptions import CSRFError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from app.config import Config
from app.core.responses import error_response, success_response
from app.extensions import cors, db, jwt, migrate
import app.models  # noqa: F401
from app.features.auth.routes import auth_blueprint
from app.features.restaurants.routes import restaurants_blueprint
from app.features.bookings.routes import bookings_blueprint
from app.features.favorites.routes import favorites_blueprint
from app.features.reviews.routes import reviews_blueprint, restaurant_reviews_blueprint


def create_app(config_class=Config):
    """Create and configure the Tablely API application."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(
        app,
        origins=app.config["FRONTEND_ORIGINS"],
        supports_credentials=True,
    )

    api_prefix = app.config["API_PREFIX"].rstrip("/")
    app.register_blueprint(auth_blueprint, url_prefix=f"{api_prefix}/auth")
    app.register_blueprint(restaurants_blueprint, url_prefix=f"{api_prefix}/restaurants")
    app.register_blueprint(bookings_blueprint, url_prefix=f"{api_prefix}/bookings")
    app.register_blueprint(favorites_blueprint, url_prefix=f"{api_prefix}/favorites")
    app.register_blueprint(reviews_blueprint, url_prefix=f"{api_prefix}/reviews")
    app.register_blueprint(restaurant_reviews_blueprint, url_prefix=f"{api_prefix}/restaurants")

    @jwt.unauthorized_loader
    def missing_token(_reason):
        return error_response("Sign in to continue.", 401)

    @jwt.invalid_token_loader
    def invalid_token(_reason):
        return error_response("The sign-in token is invalid.", 401)

    @jwt.expired_token_loader
    def expired_token(_header, _payload):
        return error_response("Your session has expired. Sign in again.", 401)

    @app.errorhandler(CSRFError)
    def csrf_error(_error):
        return error_response("The request could not be verified.", 403)

    @app.errorhandler(HTTPException)
    def http_error(error):
        return error_response(error.name, error.code or 500)

    @app.errorhandler(Exception)
    def unexpected_error(_error):
        current_app.logger.exception("Unhandled API error")
        return error_response("The request could not be completed.", 500)

    @app.get(f"{api_prefix}/health")
    def health_check():
        return success_response("API is healthy.", {"status": "ok"})

    @app.get(f"{api_prefix}/health/database")
    def database_health_check():
        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Database health check failed")
            return error_response("Database connection is unavailable.", 503)

        return success_response("Database is connected.", {"database": "connected"})

    return app


