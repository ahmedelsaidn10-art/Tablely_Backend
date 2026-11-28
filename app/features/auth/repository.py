from sqlalchemy import desc, select
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import RepositoryError
from app.extensions import db
from app.features.auth.models import EmailVerificationOtp, User


def _run_database_operation(operation):
    try:
        return operation()
    except SQLAlchemyError as error:
        db.session.rollback()
        raise RepositoryError("Authentication data could not be accessed.") from error


class AuthRepository:
    """All authentication database reads and writes live here."""

    @staticmethod
    def get_user_by_email(email):
        return _run_database_operation(
            lambda: db.session.scalar(select(User).where(User.email == email))
        )

    @staticmethod
    def get_user_by_id(user_id):
        return _run_database_operation(lambda: db.session.get(User, user_id))

    @staticmethod
    def create_user_and_otp(user, otp):
        def operation():
            db.session.add(user)
            db.session.add(otp)
            db.session.commit()
            return user
        return _run_database_operation(operation)

    @staticmethod
    def get_latest_otp(user_id):
        statement = (
            select(EmailVerificationOtp)
            .where(EmailVerificationOtp.user_id == user_id)
            .order_by(desc(EmailVerificationOtp.created_at))
            .limit(1)
        )
        return _run_database_operation(lambda: db.session.scalar(statement))

    @staticmethod
    def get_active_otp(user_id, now):
        statement = (
            select(EmailVerificationOtp)
            .where(
                EmailVerificationOtp.user_id == user_id,
                EmailVerificationOtp.consumed_at.is_(None),
                EmailVerificationOtp.expires_at > now,
            )
            .order_by(desc(EmailVerificationOtp.created_at))
            .limit(1)
        )
        return _run_database_operation(lambda: db.session.scalar(statement))

    @staticmethod
    def replace_active_otp(user_id, otp, now):
        def operation():
            active_otps = db.session.scalars(
                select(EmailVerificationOtp).where(
                    EmailVerificationOtp.user_id == user_id,
                    EmailVerificationOtp.consumed_at.is_(None),
                )
            ).all()
            for active_otp in active_otps:
                active_otp.consumed_at = now
            db.session.add(otp)
            db.session.commit()
            return otp
        return _run_database_operation(operation)

    @staticmethod
    def record_failed_otp_attempt(otp, now, max_attempts):
        def operation():
            otp.attempt_count += 1
            if otp.attempt_count >= max_attempts:
                otp.consumed_at = now
            db.session.commit()
        return _run_database_operation(operation)

    @staticmethod
    def verify_user(user, otp, now):
        def operation():
            user.email_verified = True
            otp.consumed_at = now
            db.session.commit()
            return user
        return _run_database_operation(operation)
