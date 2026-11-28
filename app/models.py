"""Load feature models so Flask-Migrate can inspect shared metadata."""

from app.features.auth.models import EmailVerificationOtp, User
from app.features.bookings.models import Booking
from app.features.favorites.models import Favorite
from app.features.restaurants.models import Restaurant
from app.features.reviews.models import Review

__all__ = [
    "Booking",
    "EmailVerificationOtp",
    "Favorite",
    "Restaurant",
    "Review",
    "User",
]
