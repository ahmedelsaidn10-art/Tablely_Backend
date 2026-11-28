from app.core.models import new_id, utc_now
from app.extensions import db


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        db.CheckConstraint("role IN ('user', 'admin')", name="ck_users_role"),
    )

    id = db.Column(db.String(36), primary_key=True, default=new_id)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user", server_default="user")
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    verification_otps = db.relationship(
        "EmailVerificationOtp",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    # Let MySQL apply ON DELETE CASCADE without SQLAlchemy nulling child foreign keys.
    bookings = db.relationship("Booking", back_populates="user", passive_deletes="all")
    favorites = db.relationship(
        "Favorite", back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    reviews = db.relationship("Review", back_populates="user", passive_deletes="all")


class EmailVerificationOtp(db.Model):
    __tablename__ = "email_verification_otps"
    __table_args__ = (
        db.Index("ix_email_verification_otps_user_expires", "user_id", "expires_at"),
    )

    id = db.Column(db.String(36), primary_key=True, default=new_id)
    user_id = db.Column(
        db.String(36),
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    otp_hash = db.Column(db.String(255), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    consumed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    user = db.relationship("User", back_populates="verification_otps")
