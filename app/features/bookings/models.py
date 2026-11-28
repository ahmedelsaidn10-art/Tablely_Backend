from app.core.models import new_id, utc_now
from app.extensions import db


class Booking(db.Model):
    __tablename__ = "bookings"
    __table_args__ = (
        db.CheckConstraint("guest_count BETWEEN 1 AND 10", name="ck_bookings_guest_count"),
        db.CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_bookings_status"),
        db.Index("ix_bookings_user_date", "user_id", "reservation_date"),
    )

    id = db.Column(db.String(36), primary_key=True, default=new_id)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    restaurant_id = db.Column(
        db.Integer,
        db.ForeignKey("restaurants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reservation_date = db.Column(db.Date, nullable=False)
    reservation_time = db.Column(db.Time, nullable=False)
    guest_count = db.Column(db.SmallInteger, nullable=False)
    special_requests = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="confirmed")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)
    cancelled_at = db.Column(db.DateTime)

    user = db.relationship("User", back_populates="bookings")
    restaurant = db.relationship("Restaurant", back_populates="bookings")
