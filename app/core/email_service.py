import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


class EmailConfigurationError(Exception):
    """SMTP settings are incomplete."""


class EmailDeliveryError(Exception):
    """The SMTP server could not accept the message."""


def ensure_email_configured():
    required = (
        current_app.config.get("MAIL_USERNAME"),
        current_app.config.get("MAIL_PASSWORD"),
        current_app.config.get("MAIL_DEFAULT_SENDER"),
    )
    if not all(required):
        raise EmailConfigurationError("Email delivery is not configured.")


def send_verification_code(recipient, code):
    ensure_email_configured()
    message = EmailMessage()
    message["Subject"] = "Your Tablely verification code"
    message["From"] = current_app.config["MAIL_DEFAULT_SENDER"]
    message["To"] = recipient
    message.set_content(
        "Use this code to verify your Tablely account: "
        f"{code}\n\nThis code expires in 10 minutes. If you did not request it, ignore this email."
    )

    try:
        with smtplib.SMTP(
            current_app.config["MAIL_SERVER"],
            current_app.config["MAIL_PORT"],
            timeout=current_app.config["MAIL_TIMEOUT"],
        ) as smtp:
            smtp.ehlo()
            if current_app.config["MAIL_USE_TLS"]:
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
            smtp.login(
                current_app.config["MAIL_USERNAME"],
                current_app.config["MAIL_PASSWORD"],
            )
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        raise EmailDeliveryError("The verification email could not be sent.") from error
