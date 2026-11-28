from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

# Extensions are initialized by the application factory.
db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
cors = CORS()
