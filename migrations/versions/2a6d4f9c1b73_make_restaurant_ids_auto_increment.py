"""make restaurant ids database generated integers
Revision ID: 2a6d4f9c1b73
Revises: 5f121c328c8b
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa

revision = "2a6d4f9c1b73"
down_revision = "5f121c328c8b"
branch_labels = None
depends_on = None

_TABLES = ("restaurants", "bookings", "favorites", "reviews")


def _require_empty_tables():
    """Refuse to rebuild tables if doing so could discard records."""
    bind = op.get_bind()
    for table in _TABLES:
        count = bind.execute(sa.text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
        if count:
            raise RuntimeError(
                f"Cannot change restaurant IDs safely: {table} contains {count} row(s). "
                "Export and map existing restaurant IDs before applying this migration."
            )


def _drop_restaurant_tables():
    # TiDB cannot alter these primary-key columns in place. The guard above
    # ensures rebuilding these empty tables cannot remove user data.
    for table in ("bookings", "favorites", "reviews", "restaurants"):
        op.drop_table(table)


def _create_restaurant_tables(restaurant_id_type, auto_increment):
    op.create_table(
        "restaurants",
        sa.Column("id", restaurant_id_type, nullable=False, autoincrement=auto_increment),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("cuisine", sa.String(length=120), nullable=False),
        sa.Column("location", sa.String(length=160), nullable=False),
        sa.Column("price", sa.String(length=60), nullable=False),
        sa.Column("rating", sa.Numeric(precision=3, scale=2), nullable=False),
        sa.Column("review_count", sa.Integer(), nullable=False),
        sa.Column("image", sa.String(length=500), nullable=False),
        sa.Column("image_alt", sa.String(length=255), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("availability", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column("hours", sa.String(length=160), nullable=False),
        sa.Column("gallery", sa.JSON(), nullable=False),
        sa.Column("menu", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("type IN ('restaurant', 'cafe')", name="ck_restaurants_type"),
        sa.CheckConstraint("rating >= 0 AND rating <= 5", name="ck_restaurants_rating"),
        sa.CheckConstraint("review_count >= 0", name="ck_restaurants_review_count"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_restaurants_type_location", "restaurants", ["type", "location"])

    op.create_table(
        "bookings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("restaurant_id", restaurant_id_type, nullable=False),
        sa.Column("reservation_date", sa.Date(), nullable=False),
        sa.Column("reservation_time", sa.Time(), nullable=False),
        sa.Column("guest_count", sa.SmallInteger(), nullable=False),
        sa.Column("special_requests", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_bookings_status"),
        sa.CheckConstraint("guest_count BETWEEN 1 AND 10", name="ck_bookings_guest_count"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name="fk_bookings_restaurant_id_restaurants", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_bookings_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_bookings_user_date", "bookings", ["user_id", "reservation_date"])

    op.create_table(
        "favorites",
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("restaurant_id", restaurant_id_type, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name="fk_favorites_restaurant_id_restaurants", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_favorites_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "restaurant_id"),
    )

    op.create_table(
        "reviews",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("restaurant_id", restaurant_id_type, nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("comment", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurants.id"], name="fk_reviews_restaurant_id_restaurants", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_reviews_user_id_users", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "restaurant_id", name="uq_reviews_user_restaurant"),
    )
    op.create_index("ix_reviews_restaurant_created", "reviews", ["restaurant_id", "created_at"])


def upgrade():
    _require_empty_tables()
    _drop_restaurant_tables()
    _create_restaurant_tables(sa.Integer(), auto_increment=True)


def downgrade():
    _require_empty_tables()
    _drop_restaurant_tables()
    _create_restaurant_tables(sa.String(length=80), auto_increment=False)
