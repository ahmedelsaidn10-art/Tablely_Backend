from app.core.models import utc_now
from app.extensions import db


class Restaurant(db.Model):
    __tablename__ = "restaurants"
    __table_args__ = (
        db.CheckConstraint("type IN ('restaurant', 'cafe')", name="ck_restaurants_type"),
        db.CheckConstraint("rating >= 0 AND rating <= 5", name="ck_restaurants_rating"),
        db.CheckConstraint("review_count >= 0", name="ck_restaurants_review_count"),
        db.Index("ix_restaurants_type_location", "type", "location"),
    )

    # MySQL assigns this ID when a restaurant is created.
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(160), nullable=False)
    type = db.Column(db.String(20), nullable=False)
    cuisine = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(160), nullable=False)
    price = db.Column(db.String(60), nullable=False)
    rating = db.Column(db.Numeric(3, 2), nullable=False, default=0)
    review_count = db.Column(db.Integer, nullable=False, default=0)
    image = db.Column(db.String(500), nullable=False)
    image_alt = db.Column(db.String(255), nullable=False, default="")
    tags = db.Column(db.JSON, nullable=False, default=list)
    availability = db.Column(db.String(160), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    address = db.Column(db.String(255), nullable=False, default="")
    hours = db.Column(db.String(160), nullable=False, default="")
    gallery = db.Column(db.JSON, nullable=False, default=list)
    menu = db.Column(db.JSON, nullable=False, default=list)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    # Preserve booking and review history; their foreign keys restrict deletion.
    bookings = db.relationship("Booking", back_populates="restaurant", passive_deletes="all")
    favorites = db.relationship(
        "Favorite", back_populates="restaurant", cascade="all, delete-orphan", passive_deletes=True
    )
    reviews = db.relationship("Review", back_populates="restaurant", passive_deletes="all")
